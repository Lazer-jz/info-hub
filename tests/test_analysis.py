# -*- coding: utf-8 -*-
"""S3 结构化分析：框架库 + 端到端流程（用替身 LLM，不联网）。"""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from backend.agents import analysis, frameworks, meta, research


class _FakeLLM:
    async def chat(self, messages, **kwargs):
        sys = messages[0]["content"]
        if "结构化分析师" in sys:
            return json.dumps(
                {"branches": ["市场", "竞争", "财务"], "hypotheses": ["市场在增长"]},
                ensure_ascii=False)
        if "采集官" in sys:
            return json.dumps(
                {"findings": [{"id": "f1", "source": "s", "url": "u", "content": "要点"}]},
                ensure_ascii=False)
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


class TestFrameworks(unittest.TestCase):
    def test_has_analysis_and_mental_models(self):
        self.assertGreaterEqual(len(frameworks.FRAMEWORKS), 15)
        self.assertEqual(len(frameworks.MENTAL_MODELS), 8)

    def test_names(self):
        self.assertEqual(frameworks.framework_name("five_forces"), "波特五力")
        self.assertEqual(frameworks.framework_name("dalio_debt"), "达利欧·债务周期")


class _MetaFakeLLM:
    async def chat(self, messages, **kwargs):
        sys = messages[0]["content"]
        if "分析框架路由器" in sys:
            return json.dumps({"frameworks": ["swot"], "reasons": ["适合快速摸底"]}, ensure_ascii=False)
        if "用 SWOT 把问题分解" in sys:
            return json.dumps({"branches": ["优势", "劣势", "机会", "威胁"], "hypotheses": []}, ensure_ascii=False)
        if "采集官" in sys:
            return json.dumps({"findings": [{"id": "f1", "source": "s", "url": "u", "content": "要点"}]}, ensure_ascii=False)
        if "按 SWOT 框架输出" in sys:
            return "# SWOT 报告\n优势……"
        if "首席分析师" in sys:
            return "# 结论先行\n框架共识。"
        return "{}"


class TestDeepAnalysisFlow(unittest.TestCase):
    def test_end_to_end_issue_tree(self):
        fake = _FakeLLM()
        with patch.object(research.websearch, "search_web", new=AsyncMock(return_value=[])), \
             patch.object(research.retrieval, "retrieve", return_value=[]):
            evs = asyncio.run(_collect(analysis.deep_analysis("ai", "问题", llm=fake)))

        events = [e["event"] for e in evs]
        agents = [e.get("agent") for e in evs if e.get("agent")]
        for a in ("structure", "researcher", "hypothesis", "editor"):
            self.assertIn(a, agents)
        self.assertNotIn("domain", agents)  # 多视角步骤已并入框架，不再单独出现
        done = [e for e in evs if e["event"] == "run.complete"][-1]
        self.assertEqual(done["status"], "done")
        self.assertIn("结论", done.get("report", ""))


class TestMetaAnalysis(unittest.TestCase):
    def test_end_to_end(self):
        fake = _MetaFakeLLM()
        with patch.object(research.websearch, "search_web", new=AsyncMock(return_value=[])), \
             patch.object(research.retrieval, "retrieve", return_value=[]):
            evs = asyncio.run(_collect(meta.meta_analysis("ai", "问题", llm=fake)))

        events = [e["event"] for e in evs]
        agents = [e.get("agent") for e in evs if e.get("agent")]
        for a in ("router", "framework_analysis", "synthesizer"):
            self.assertIn(a, agents)
        done = [e for e in evs if e["event"] == "run.complete"][-1]
        self.assertEqual(done["status"], "done")
        self.assertIn("共识", done.get("report", ""))


if __name__ == "__main__":
    unittest.main()
