"""智能体军团核心：预算、LLM 客户端、Agent、编排器。

设计要点：
  - 每个 Agent 无状态（prompt + 输入 + 输出 schema），可独立测试；
  - LLMClient 统一记账 / JSON 模式 / 超时，接入每日 token 硬预算；
  - Orchestrator 只负责串联 / 并联与产物传递，不关心具体业务。
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

import httpx

from .. import config, db

log = logging.getLogger("agents.core")


class NoApiKeyError(Exception):
    pass


class BudgetExceeded(Exception):
    def __init__(self, limit: int, spent: int):
        self.limit = limit
        self.spent = spent
        super().__init__(f"超出每日 token 预算：已用 {spent} / 上限 {limit}")


@dataclass
class Budget:
    """每日 token 预算。limit=0 表示不限制。"""

    limit: int
    spent: int = 0

    def charge(self, n: int) -> None:
        self.spent += n
        if self.limit > 0 and self.spent > self.limit:
            raise BudgetExceeded(self.limit, self.spent)

    @property
    def remaining(self) -> int:
        return -1 if self.limit <= 0 else max(0, self.limit - self.spent)


_default_budget: Budget | None = None


def get_budget() -> Budget:
    """懒加载单例预算：从 DB 读取今日已用量作为起点（避免 import 期触库）。"""
    global _default_budget
    if _default_budget is None:
        _default_budget = Budget(config.DAILY_TOKEN_BUDGET, spent=db.tokens_used_today())
    return _default_budget


class LLMClient:
    """DeepSeek（OpenAI 兼容）调用封装：统一记账 + JSON 模式 + 每日预算。"""

    def __init__(self) -> None:
        self._budget: Budget | None = None

    @property
    def headers(self) -> dict[str, str]:
        if not config.DEEPSEEK_API_KEY:
            raise NoApiKeyError("未配置 DEEPSEEK_API_KEY，请复制 .env.example 为 .env 并填入密钥")
        return {
            "Authorization": f"Bearer {config.DEEPSEEK_API_KEY}",
            "Content-Type": "application/json",
        }

    @property
    def url(self) -> str:
        return config.DEEPSEEK_BASE_URL.rstrip("/") + "/chat/completions"

    @staticmethod
    def build_payload(messages: list[dict], model: str = None, temperature: float = 0.3,
                      max_tokens: int = 1500, json_mode: bool = False,
                      thinking: str = "disabled", reasoning_effort: str = None,
                      stream: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model or config.DEEPSEEK_MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
        }
        # deepseek-flash 默认开启思考模式；日常摘要/解读/对话用非思考，简报用思考。
        payload["thinking"] = {"type": thinking}
        if reasoning_effort:
            payload["reasoning_effort"] = reasoning_effort
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _ensure_budget(self) -> Budget:
        if self._budget is None:
            self._budget = get_budget()
        return self._budget

    def _account(self, n: int) -> None:
        if n <= 0:
            return
        try:
            self._ensure_budget().charge(n)
        except BudgetExceeded:
            log.warning("每日 token 预算已用尽")
            raise
        try:
            db.add_token_usage(n)
        except Exception as e:  # noqa: BLE001
            log.warning("记录 token 用量失败: %s", e)

    async def chat(self, messages: list[dict], *, model: str = None, temperature: float = 0.3,
                   max_tokens: int = 1500, json_mode: bool = False,
                   thinking: str = "disabled", reasoning_effort: str = None) -> str:
        budget = self._ensure_budget()
        if budget.remaining == 0:
            raise BudgetExceeded(budget.limit, budget.spent)
        payload = self.build_payload(messages, model, temperature, max_tokens,
                                     json_mode, thinking, reasoning_effort, stream=False)
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(self.url, headers=self.headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        usage = 0
        try:
            usage = int(data.get("usage", {}).get("total_tokens", 0))
        except (TypeError, ValueError):
            usage = 0
        self._account(usage)
        return (data["choices"][0]["message"].get("content") or "").strip()


@dataclass
class Agent:
    """无状态智能体：name + system prompt + 模型参数 + 输出模式。"""

    name: str
    system: str
    model: str = "deepseek-flash"
    temperature: float = 0.3
    max_tokens: int = 2000
    json_mode: bool = False
    thinking: str = "disabled"
    reasoning_effort: str | None = None

    async def run(self, user: str, llm: LLMClient, **kwargs) -> Any:
        raw = await llm.chat(
            [{"role": "system", "content": self.system}, {"role": "user", "content": user}],
            model=self.model, temperature=self.temperature,
            max_tokens=self.max_tokens, json_mode=self.json_mode,
            thinking=self.thinking, reasoning_effort=self.reasoning_effort, **kwargs,
        )
        if self.json_mode:
            return json.loads(raw)
        return raw


class Orchestrator:
    """薄编排：串行 pipeline / 并行 / 有界 refine。"""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm or LLMClient()

    async def pipeline(self, steps: list[tuple[Agent, Any]]) -> dict[str, Any]:
        """steps: [(agent, prompt)]，prompt 可为字符串或 callable(ctx)。"""
        ctx: dict[str, Any] = {}
        for agent, prompt in steps:
            user = prompt(ctx) if callable(prompt) else prompt
            ctx[agent.name] = await agent.run(user, self.llm)
        return ctx

    async def parallel(self, tasks: list[tuple[Agent, str]]) -> list[Any]:
        import asyncio
        return await asyncio.gather(*(agent.run(user, self.llm) for agent, user in tasks))

    async def refine(self, generate: Agent, critique: Agent, draft: str, max_rounds: int = 2) -> str:
        for _ in range(max_rounds):
            fb = await critique.run(draft, self.llm)
            problems = fb.get("problems") if isinstance(fb, dict) else None
            if not problems:
                break
            draft = await generate.run(
                draft + "\n\n【修改意见】\n" + json.dumps(fb, ensure_ascii=False), self.llm
            )
        return draft
