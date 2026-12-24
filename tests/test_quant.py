# -*- coding: utf-8 -*-
"""S5：确定性计算 safe_eval 与 Quant/Visualizer 角色。"""
import asyncio
import json
import unittest

from backend import config
from backend.agents import quant, registry


class TestSafeEval(unittest.TestCase):
    def test_basic_arith(self):
        self.assertEqual(quant.safe_eval("a * b + c", {"a": 2, "b": 3, "c": 4}), 10.0)

    def test_pow_and_funcs(self):
        self.assertEqual(quant.safe_eval("a ** b", {"a": 2, "b": 3}), 8.0)
        self.assertEqual(quant.safe_eval("sqrt(16) + log10(100)", {}), 6.0)

    def test_unknown_variable_raises(self):
        with self.assertRaises(ValueError):
            quant.safe_eval("a + b", {"a": 1})

    def test_rejects_attribute_access(self):
        with self.assertRaises(ValueError):
            quant.safe_eval("a.b", {"a": 1})

    def test_rejects_import(self):
        with self.assertRaises(ValueError):
            quant.safe_eval("__import__('os')", {})


class _FakeLLM:
    async def chat(self, messages, **kwargs):
        return json.dumps(
            {"expression": "a * b + c", "variables": {"a": 2, "b": 3, "c": 4},
             "unit": "元", "assumptions": ["x"]}, ensure_ascii=False)


class TestQuant(unittest.TestCase):
    def test_roles_shape(self):
        self.assertTrue(registry.QUANT.json_mode)
        self.assertTrue(registry.VISUALIZER.json_mode)
        self.assertEqual(registry.QUANT.model, config.DEEPSEEK_MODEL)

    def test_quant_calc(self):
        out = asyncio.run(quant.quant_calc("测算", "数据", llm=_FakeLLM()))
        self.assertTrue(out["ok"])
        self.assertEqual(out["result"], 10.0)
        self.assertEqual(out["unit"], "元")


if __name__ == "__main__":
    unittest.main()
