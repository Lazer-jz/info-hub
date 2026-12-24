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
    def test_journal_is_tier1(self):
        r = source_credibility.score_source("https://www.nature.com/articles/abc", "Nature")
        self.assertEqual(r["tier"], 1)
        self.assertEqual(r["kind"], "journal")
        self.assertEqual(r["label"], "同行评审")

    def test_official_gov_cn(self):
        # 国家统计局（.gov.cn）应被识别为官方机构，而非漏标成“一般”
        r = source_credibility.score_source("https://www.stats.gov.cn/sj/zxfb/", "国家统计局")
        self.assertEqual(r["tier"], 1)
        self.assertEqual(r["kind"], "official")
        self.assertEqual(r["label"], "官方机构")

    def test_gov_cn_tld_rule(self):
        # 未收录的政府子域名也应按 .gov 规则判定
        r = source_credibility.score_source("https://www.moe.gov.cn/jyb_xwfb/", "教育部")
        self.assertEqual(r["kind"], "official")
        self.assertEqual(r["tier"], 1)

    def test_arxiv_is_preprint(self):
        r = source_credibility.score_source("https://arxiv.org/abs/2401.00001", "arXiv")
        self.assertEqual(r["kind"], "preprint")
        self.assertEqual(r["tier"], 3)
        self.assertEqual(r["label"], "预印本")

    def test_official_blog_has_stance(self):
        r = source_credibility.score_source("https://openai.com/news/xyz", "OpenAI")
        self.assertEqual(r["kind"], "blog")
        self.assertEqual(r["tier"], 3)
        self.assertEqual(r["label"], "官方信源")

    def test_junk_domain(self):
        r = source_credibility.score_source("https://bit.ly/xyz", "short")
        self.assertEqual(r["tier"], 4)
        self.assertEqual(r["kind"], "junk")

    def test_authority_factor(self):
        self.assertAlmostEqual(source_credibility.authority_factor("https://www.nature.com/x"), 1.0)
        self.assertLess(source_credibility.authority_factor("https://example.com/x"), 1.0)
        # 预印本/官方博客的权威因子应低于同行评审期刊
        self.assertLess(source_credibility.authority_factor("https://arxiv.org/abs/1"), 1.0)


class TestFtsUsable(unittest.TestCase):
    def test_short_keyword_unusable(self):
        self.assertFalse(db._fts_usable("AI"))
        self.assertFalse(db._fts_usable("模"))

    def test_long_keyword_usable(self):
        self.assertTrue(db._fts_usable("人工智能"))
        self.assertTrue(db._fts_usable("OpenAI"))


if __name__ == "__main__":
    unittest.main()
