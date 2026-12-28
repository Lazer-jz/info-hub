"""SM-2 间隔重复算法（SuperMemo SM-2，https://super-memory.com/english/ol/sm2.htm）。

纯确定性实现，零依赖；参考 Anki / mnemosyne 的 SM-2 实现。
质量分 quality（0-5）：
  0 = 完全忘记，1 = 答错，2 = 答错但接近，3 = 答对但困难，4 = 答对但犹豫，5 = 完全掌握
"""
from __future__ import annotations

EF_MIN = 1.3  # 难度系数下限（EF 不会无限下跌）


def sm2_update(ef: float, interval: int, repetitions: int, quality: int) -> tuple[float, int, int]:
    """返回 (ef', interval_days', repetitions')。

    - quality < 3：遗忘 → 重置重复次数，1 天后复习，EF 不变；
    - quality >= 3：记住 → 间隔依次 1 / 6 / round(interval×EF)，EF 按标准公式调整。
    """
    if quality < 3:
        return max(ef, EF_MIN), 1, 0
    if repetitions == 0:
        nxt = 1
    elif repetitions == 1:
        nxt = 6
    else:
        nxt = round(interval * ef)
    ef2 = ef + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    return max(ef2, EF_MIN), max(nxt, 1), repetitions + 1


def quality_from_grade(grade: str) -> int:
    """把「忘记 / 困难 / 良好 / 轻松」映射为 SM-2 质量分。"""
    mapping = {"again": 2, "hard": 3, "good": 4, "easy": 5}
    return mapping.get((grade or "").strip().lower(), 4)
