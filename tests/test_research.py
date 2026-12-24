# -*- coding: utf-8 -*-
"""S2 深度研究：混合路由 + Plan-Execute-Synthesize 流程（用替身 LLM，不联网）。"""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from backend import config
from backend.agents import registry, research


class _FakeLLM:
    """按 system prompt 分支返回固定结果，模拟 planner/researcher/editor。"""
    async def chat(self, messages, **kwargs):
        sys = messages[0]["content"]
        if "研究指挥官" in sys:
            return json.dumps(
                {"subtasks": [{"id": "t1", "question": "子问题A"},
                              {"id": "t2", "question": "子问题B"}]},
                ensure_ascii=False)
        if "采集官" in sys:
            return json.dumps(
                {"findings": [{"id": "f1", "source": "s", "url": "u", "content": "要点"}]},
                ensure_ascii=False)
        if "主编" in sys:
            return "# 结论\n这是报告正文。"
        return "{}"


async def _collect(gen):
    out = []
    async for ev in gen:
        out.append(ev)
    return out


class TestHybridRouting(unittest.TestCase):
    def test_planner_editor_use_reasoner_model(self):
        self.assertEqual(registry.PLANNER.model, config.DEEPSEEK_REASONER_MODEL)
        self.assertEqual(registry.EDITOR.model, config.DEEPSEEK_REASONER_MODEL)

    def test_researcher_factchecker_use_chat_model(self):
        self.assertEqual(registry.RESEARCHER.model, config.DEEPSEEK_MODEL)
        self.assertEqual(registry.FACT_CHECKER.model, config.DEEPSEEK_MODEL)

    def test_planner_editor_thinking_enabled(self):
        self.assertEqual(registry.PLANNER.thinking, "enabled")
        self.assertEqual(registry.EDITOR.thinking, "enabled")


class TestDeepResearchFlow(unittest.TestCase):
    def test_end_to_end(self):
        fake = _FakeLLM()
        with patch.object(research.websearch, "search_web", new=AsyncMock(return_value=[])), \
             patch.object(research.retrieval, "retrieve", return_value=[]):
            evs = asyncio.run(_collect(research.deep_research("ai", "问题", llm=fake)))

        events = [e["event"] for e in evs]
        agents = [e.get("agent") for e in evs if e.get("agent")]
        self.assertIn("run.start", events)
        self.assertIn("planner", agents)
        self.assertIn("researcher", agents)
        self.assertIn("editor", agents)
        done = [e for e in evs if e["event"] == "run.complete"][-1]
        self.assertEqual(done["status"], "done")
        self.assertIn("报告正文", done.get("report", ""))


if __name__ == "__main__":
    unittest.main()
