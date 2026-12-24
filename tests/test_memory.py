# -*- coding: utf-8 -*-
"""S6：Critic / Reviser / Memory 角色与记忆召回。"""
import asyncio
import json
import unittest
from unittest.mock import patch

from backend import config
from backend.agents import memory, registry


class TestS6Roles(unittest.TestCase):
    def test_critic_shape(self):
        self.assertTrue(registry.CRITIC.json_mode)
        self.assertEqual(registry.CRITIC.model, config.DEEPSEEK_MODEL)

    def test_reviser_uses_reasoner(self):
        self.assertEqual(registry.REVISER.model, config.DEEPSEEK_REASONER_MODEL)
        self.assertFalse(registry.REVISER.json_mode)

    def test_memory_shape(self):
        self.assertTrue(registry.MEMORY.json_mode)
        self.assertEqual(registry.MEMORY.model, config.DEEPSEEK_MODEL)


class TestMemory(unittest.TestCase):
    def test_recall_empty_question(self):
        items = [{"topic": "t", "content": "c", "tags": "[]"}]
        with patch.object(memory.db, "list_memories", return_value=items):
            self.assertEqual(memory.recall(""), items)

    def test_memory_context(self):
        items = [{"topic": "OpenAI 融资", "content": "完成新一轮融资", "tags": "[]"}]
        with patch.object(memory, "recall", return_value=items):
            out = memory.memory_context("OpenAI 融资情况")
        self.assertIn("OpenAI", out)
        self.assertIn("长期记忆", out)


class _FakeLLM:
    async def chat(self, messages, **kwargs):
        return json.dumps({"topic": "主题", "summary": "结论", "tags": ["x"]}, ensure_ascii=False)


class TestRemember(unittest.TestCase):
    def test_remember(self):
        with patch.object(memory.db, "save_memory", return_value=1) as sm:
            out = asyncio.run(memory.remember("ai", "问题", "回答", llm=_FakeLLM()))
        self.assertEqual(out, 1)
        sm.assert_called_once()


if __name__ == "__main__":
    unittest.main()
