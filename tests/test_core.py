# -*- coding: utf-8 -*-
"""核心纯函数回归测试（不联网、不依赖数据库）。运行：python -m unittest discover -s tests -v"""
import unittest

from backend import db, dedup, source_credibility


class TestDedup(unittest.TestCase):
    def test_content_vector_roundtrip(self):
        v = dedup.content_vector("量子计算与机器学习 量子计算")
        self.assertTrue(v)
        self.assertNotEqual(v, "{}")
        # 相同内容应高度相似
        a = dedup.content_vector("OpenAI 发布新一代大模型 GPT")
        b = dedup.content_vector("OpenAI 发布新一代大模型 GPT")
        self.assertAlmostEqual(dedup.content_similarity(a, b), 1.0, places=3)

    def test_content_vector_empty(self):
        self.assertEqual(dedup.content_vector(""), "{}")

    def test_normalize_title(self):
        self.assertEqual(dedup.normalize_title("Hello, World!"), "helloworld")

    def test_simhash_hamming(self):
        h = dedup.simhash("hello world")
        self.assertEqual(dedup.hamming(h, h), 0)


class TestCredibility(unittest.TestCase):
    def test_tier1(self):
        r = source_credibility.score_source("https://www.nature.com/articles/abc", "Nature")
        self.assertEqual(r["tier"], 1)
        self.assertEqual(r["label"], "权威")

    def test_junk_domain(self):
        r = source_credibility.score_source("https://bit.ly/xyz", "short")
        self.assertEqual(r["tier"], 4)

    def test_authority_factor(self):
        self.assertAlmostEqual(source_credibility.authority_factor("https://www.nature.com/x"), 1.0)
        self.assertLess(source_credibility.authority_factor("https://example.com/x"), 1.0)


class TestFtsUsable(unittest.TestCase):
    def test_short_keyword_unusable(self):
        self.assertFalse(db._fts_usable("AI"))
        self.assertFalse(db._fts_usable("模"))

    def test_long_keyword_usable(self):
        self.assertTrue(db._fts_usable("人工智能"))
        self.assertTrue(db._fts_usable("OpenAI"))


if __name__ == "__main__":
    unittest.main()
