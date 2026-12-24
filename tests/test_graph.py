# -*- coding: utf-8 -*-
"""S4 知识图谱：抽取角色形状 + 符号关联查询（monkeypatch 数据层，不联网）。"""
import unittest
from unittest.mock import patch

from backend import config
from backend.agents import graph, registry


class TestGraphExtractor(unittest.TestCase):
    def test_shape(self):
        self.assertTrue(registry.GRAPH_EXTRACTOR.json_mode)
        self.assertEqual(registry.GRAPH_EXTRACTOR.model, config.DEEPSEEK_MODEL)


class TestGraphQuery(unittest.TestCase):
    def test_graph_context_hit(self):
        rels = [{"head": "微软", "relation": "投资", "tail": "OpenAI", "evidence": ""}]
        with patch.object(graph.db, "list_entity_names", return_value=["OpenAI", "微软", "GPT"]), \
             patch.object(graph.db, "relations_for_entities", return_value=rels):
            out = graph.graph_context("微软与OpenAI的关系")
        self.assertIn("投资", out)
        self.assertIn("OpenAI", out)

    def test_graph_context_no_match(self):
        with patch.object(graph.db, "list_entity_names", return_value=["OpenAI"]):
            self.assertEqual(graph.graph_context("量子计算"), "")

    def test_query_entity(self):
        rels = [{"head": "微软", "relation": "投资", "tail": "OpenAI", "evidence": ""}]
        with patch.object(graph.db, "relations_for_entities", return_value=rels):
            out = graph.query_entity("微软")
        self.assertIn("OpenAI", out["neighbors"])
        self.assertEqual(len(out["relations"]), 1)


if __name__ == "__main__":
    unittest.main()
