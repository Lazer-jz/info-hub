# -*- coding: utf-8 -*-
"""智能体军团核心与 FactChecker 的纯逻辑回归测试（不联网、不触库）。"""
import unittest

from backend import config
from backend.agents import registry
from backend.agents.core import (
    Agent, Budget, BudgetExceeded, LLMClient, NoApiKeyError, Orchestrator,
)


class TestBudget(unittest.TestCase):
    def test_charge_within_limit(self):
        b = Budget(limit=100, spent=50)
        b.charge(30)
        self.assertEqual(b.spent, 80)
        self.assertEqual(b.remaining, 20)

    def test_charge_over_limit_raises(self):
        b = Budget(limit=100, spent=90)
        with self.assertRaises(BudgetExceeded):
            b.charge(20)

    def test_unlimited(self):
        b = Budget(limit=0)
        b.charge(99999)
        self.assertEqual(b.remaining, -1)


class TestLLMClient(unittest.TestCase):
    def test_build_payload_default(self):
        p = LLMClient.build_payload([{"role": "user", "content": "hi"}])
        self.assertEqual(p["model"], config.DEEPSEEK_MODEL)
        self.assertFalse(p["stream"])
        self.assertEqual(p["thinking"], {"type": "disabled"})
        self.assertNotIn("response_format", p)

    def test_build_payload_json_and_thinking(self):
        p = LLMClient.build_payload([], model="x", json_mode=True,
                                    thinking="enabled", reasoning_effort="low", stream=True)
        self.assertTrue(p["stream"])
        self.assertEqual(p["response_format"], {"type": "json_object"})
        self.assertEqual(p["thinking"], {"type": "enabled"})
        self.assertEqual(p["reasoning_effort"], "low")

    def test_headers_require_key(self):
        saved = config.DEEPSEEK_API_KEY
        config.DEEPSEEK_API_KEY = ""
        try:
            with self.assertRaises(NoApiKeyError):
                _ = LLMClient().headers
        finally:
            config.DEEPSEEK_API_KEY = saved


class _FakeLLM:
    """最小 LLM 替身，验证 Agent.run 的组装与 JSON 解析。"""
    def __init__(self, reply: str):
        self.reply = reply
        self.last_kwargs = None

    async def chat(self, messages, **kwargs):
        self.last_kwargs = kwargs
        self.last_messages = messages
        return self.reply


class TestAgent(unittest.TestCase):
    def test_json_agent_run(self):
        a = Agent(name="x", system="sys", json_mode=True, model="m1", temperature=0.0)
        fake = _FakeLLM('{"checks": []}')
        import asyncio
        out = asyncio.run(a.run("hello", fake))
        self.assertEqual(out, {"checks": []})
        self.assertEqual(fake.last_kwargs["model"], "m1")
        self.assertEqual(fake.last_kwargs["temperature"], 0.0)
        self.assertTrue(fake.last_kwargs["json_mode"])


class TestRegistry(unittest.TestCase):
    def test_factchecker_shape(self):
        self.assertEqual(registry.FACT_CHECKER.name, "factchecker")
        self.assertTrue(registry.FACT_CHECKER.json_mode)


if __name__ == "__main__":
    unittest.main()
