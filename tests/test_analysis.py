# -*- coding: utf-8 -*-
"""S3 结构化分析：问题树/MECE + 假设检验 + 多视角（用替身 LLM，不联网）。"""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from backend import config
from backend.agents import registry, analysis, research


class _FakeLLM:
    async def chat(self, messages, **kwargs):
        sys = messages[0]["content"]
        if "结构化分析师" in sys:
            return json.dumps(
                {"issue_tree": {"root": "问题", "branches": ["市场", "竞争", "财务"]},
                 "hypotheses": ["市场在增长"]}, ensure_ascii=False)
        if "采集官" in sys:
            return json.dumps(
                {"findings": [{"id": "f1", "source": "s", "url": "u", "content": "要点"}]},
                ensure_ascii=False)
        if "行业研究员" in sys:
            return json.dumps({"perspectives": [{"name": "技术", "key_points": ["p"],
                                                  "open_questions": ["q"]}]}, ensure_ascii=False)
        if "假设检验官" in sys:
            return json.dumps({"tests": [{"hypothesis": "市场在增长", "verdict": "supported",
                                          "evidence": "e", "confidence": 0.9}]}, ensure_ascii=False)
        if "麦肯锡式咨询分析师" in sys:
            return "# 执行摘要\n结论。"
        return "{}"


async def _collect(gen):
    out = []
    async for ev in gen:
        out.append(ev)
    return out


class TestS3Roles(unittest.TestCase):
    def test_structure_uses_reasoner(self):
        self.assertEqual(registry.STRUCTURE.model, config.DEEPSEEK_REASONER_MODEL)
        self.assertEqual(registry.DOMAIN.model, config.DEEPSEEK_REASONER_MODEL)
        self.assertEqual(registry.ANALYST_EDITOR.model, config.DEEPSEEK_REASONER_MODEL)

    def test_hypothesis_uses_chat(self):
        self.assertEqual(registry.HYPOTHESIS.model, config.DEEPSEEK_MODEL)


class TestDeepAnalysisFlow(unittest.TestCase):
    def test_end_to_end(self):
        fake = _FakeLLM()
        with patch.object(research.websearch, "search_web", new=AsyncMock(return_value=[])), \
             patch.object(research.retrieval, "retrieve", return_value=[]):
            evs = asyncio.run(_collect(analysis.deep_analysis("ai", "问题", llm=fake)))

        events = [e["event"] for e in evs]
        agents = [e.get("agent") for e in evs if e.get("agent")]
        for a in ("structure", "researcher", "domain", "hypothesis", "editor"):
            self.assertIn(a, agents)
        done = [e for e in evs if e["event"] == "run.complete"][-1]
        self.assertEqual(done["status"], "done")
        self.assertIn("结论", done.get("report", ""))


if __name__ == "__main__":
    unittest.main()
