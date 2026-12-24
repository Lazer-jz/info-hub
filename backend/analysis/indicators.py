"""确定性分析指标算法：纯 Python，无 LLM、无随机性，结果可复现、误差可控。

这些是「准确、误差小」的核心：所有数值由确定性计算得出，绝不依赖模型编数。
"""
from __future__ import annotations

import math
from typing import Optional


def returns(values: list[float]) -> list[Optional[float]]:
    """逐期收益率（首期为 None）。"""
    out: list[Optional[float]] = [None]
    for i in range(1, len(values)):
        prev, cur = values[i - 1], values[i]
        out.append((cur - prev) / abs(prev) if prev not in (0, None) else None)
    return out


def sma(values: list[float], window: int) -> list[Optional[float]]:
    """简单移动平均（前 window-1 个为 None）。"""
    out: list[Optional[float]] = []
    s = 0.0
    q: list[float] = []
    for v in values:
        q.append(v)
        s += v
        if len(q) > window:
            s -= q.pop(0)
        out.append(s / window if len(q) == window else None)
    return out


def ema(values: list[float], window: int) -> list[Optional[float]]:
    """指数移动平均（自首值起算）。"""
    k = 2.0 / (window + 1)
    out: list[Optional[float]] = []
    prev: Optional[float] = None
    for v in values:
        prev = v if prev is None else v * k + prev * (1 - k)
        out.append(prev)
    return out


def rsi(values: list[float], window: int = 14) -> list[Optional[float]]:
    """相对强弱指标 RSI（Wilder 平滑，0-100）。"""
    n = len(values)
    out: list[Optional[float]] = [None] * n
    if n <= window:
        return out
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, n):
        d = values[i] - values[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_gain = sum(gains[:window]) / window
    avg_loss = sum(losses[:window]) / window
    out[window] = 100.0 if avg_loss == 0 else 100.0 - 100.0 / (1 + avg_gain / avg_loss)
    for i in range(window + 1, n):
        d = values[i] - values[i - 1]
        g = max(d, 0.0)
        l = max(-d, 0.0)
        avg_gain = (avg_gain * (window - 1) + g) / window
        avg_loss = (avg_loss * (window - 1) + l) / window
        out[i] = 100.0 if avg_loss == 0 else 100.0 - 100.0 / (1 + avg_gain / avg_loss)
    return out


def macd(values: list[float], fast: int = 12, slow: int = 26, signal: int = 9):
    """返回 (macd 线, 信号线, 柱状图)，均与输入等长（前 slow-1 个为 None）。"""
    ema_fast = ema(values, fast)
    ema_slow = ema(values, slow)
    macd_line: list[Optional[float]] = [
        (a - b) if a is not None and b is not None else None
        for a, b in zip(ema_fast, ema_slow)
    ]
    valid = [x for x in macd_line if x is not None]
    sig_valid = ema(valid, signal) if valid else []
    signal_line: list[Optional[float]] = [None] * (len(macd_line) - len(sig_valid)) + sig_valid
    hist = [
        (m - s) if m is not None and s is not None else None
        for m, s in zip(macd_line, signal_line)
    ]
    return macd_line, signal_line, hist


def rolling_std(values: list[float], window: int) -> list[Optional[float]]:
    """滚动标准差（前 window-1 个为 None，样本标准差）。"""
    out: list[Optional[float]] = []
    q: list[float] = []
    for v in values:
        q.append(v)
        if len(q) > window:
            q.pop(0)
        if len(q) == window and window > 1:
            mean = sum(q) / window
            out.append(math.sqrt(sum((x - mean) ** 2 for x in q) / (window - 1)))
        else:
            out.append(None)
    return out


def momentum(values: list[float], window: int) -> list[Optional[float]]:
    """动量（当前值 / window 期前值 - 1）。"""
    out: list[Optional[float]] = [None] * len(values)
    for i in range(window, len(values)):
        base = values[i - window]
        out[i] = values[i] / abs(base) - 1 if base not in (0, None) else None
    return out


def yoy(current: float, previous: float) -> Optional[float]:
    """同比增速（%）。"""
    return (current - previous) / abs(previous) * 100 if previous not in (0, None) else None


def trend_slope(values: list[float]) -> Optional[float]:
    """最小二乘线性趋势斜率（每期变化量）。"""
    xs = [x for x in values if x is not None]
    n = len(xs)
    if n < 2:
        return None
    mx = (n - 1) / 2.0
    my = sum(xs) / n
    num = sum((i - mx) * (x - my) for i, x in enumerate(xs))
    den = sum((i - mx) ** 2 for i in range(n))
    return num / den if den else 0.0


def summarize(values: list[float]) -> dict:
    """一键摘要：最新值、区间涨跌、均值、极值、趋势斜率。"""
    xs = [x for x in values if x is not None]
    if not xs:
        return {"count": 0}
    first, last = xs[0], xs[-1]
    chg = (last - first) / abs(first) if first else 0.0
    slope = trend_slope(xs)
    return {
        "count": len(xs),
        "latest": round(last, 4),
        "first": round(first, 4),
        "change_pct": round(chg * 100, 2),
        "mean": round(sum(xs) / len(xs), 4),
        "min": round(min(xs), 4),
        "max": round(max(xs), 4),
        "slope": round(slope, 6) if slope is not None else None,
    }
