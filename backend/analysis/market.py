"""经济/股票数据分析：权威数据源（AKShare）+ 确定性指标 + 缓存/容错。

原则：数据来自权威源（国家统计局/央行/交易所，经 AKShare 聚合）；所有分析用确定性算法计算，
不依赖 LLM 编数；数据源不可用/未安装时返回明确提示，不造假。
"""
from __future__ import annotations

import logging
import time
from typing import Any

from .. import config
from . import indicators as ind

log = logging.getLogger("analysis.market")

_CACHE: dict[str, tuple[float, Any]] = {}
_TTL = 600.0  # 缓存 10 分钟


def _cached(key: str):
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < _TTL:
        return hit[1]
    return None


def _set_cache(key: str, val: Any) -> None:
    _CACHE[key] = (time.time(), val)
    if len(_CACHE) > 100:
        oldest = min(_CACHE, key=lambda k: _CACHE[k][0])
        _CACHE.pop(oldest, None)


def _import_ak():
    try:
        import akshare as ak
        return ak
    except Exception:  # noqa: BLE001
        return None


# ---------- 宏观指标（权威源：国家统计局 / 央行） ----------

_MACRO_SPEC = {
    "pmi": ("macro_china_pmi", "制造业 PMI", "制造业-指数", "月份"),
    "cpi": ("macro_china_cpi", "CPI 同比(%)", "全国-同比增长", "月份"),
    "ppi": ("macro_china_ppi", "PPI 同比(%)", "当月同比增长", "月份"),
    "gdp": ("macro_china_gdp", "GDP 同比(%)", "国内生产总值-同比增长", "季度"),
}


def list_indicators() -> list[dict]:
    return [{"key": k, "name": v[1]} for k, v in _MACRO_SPEC.items()]


def fetch_macro(indicator_key: str) -> dict:
    """抓取权威宏观指标序列。返回 {ok, key, name, dates, values, summary, source, note?}。"""
    spec = _MACRO_SPEC.get(indicator_key)
    if not spec:
        return {"ok": False, "note": f"未知指标：{indicator_key}"}
    cache_key = f"macro:{indicator_key}"
    cached = _cached(cache_key)
    if cached is not None:
        return cached
    if not config.MARKET_DATA_ENABLED:
        return {"ok": False, "note": "市场数据功能未启用"}
    ak = _import_ak()
    if ak is None:
        return {"ok": False, "note": "未安装 akshare，无法拉取权威数据"}
    fn_name, name, value_col, date_col = spec
    try:
        df = getattr(ak, fn_name)()
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "note": f"数据源调用失败：{e}"}
    if df is None or value_col not in df.columns or date_col not in df.columns:
        return {"ok": False, "note": f"数据源返回格式异常（缺列）"}
    # AKShare 宏观数据多为「新→旧」降序；取最新 60 条并反转为时间正序
    rows = df[[date_col, value_col]].dropna().head(60).iloc[::-1].values.tolist()
    dates = [str(r[0]) for r in rows]
    values = [float(r[1]) for r in rows]
    result = {
        "ok": True, "key": indicator_key, "name": name,
        "dates": dates, "values": values, "summary": ind.summarize(values),
        "source": "国家统计局 / 中国人民银行（经 AKShare 聚合）",
    }
    _set_cache(cache_key, result)
    return result


# ---------- 股票走势（A股） ----------

def fetch_stock(code: str, adjust: str = "qfq") -> dict:
    """A股日线 + 技术分析。返回 {ok, code, dates, close, ma5, ma20, rsi14, macd, latest, source, note?}。"""
    code = (code or "").strip()
    if not code:
        return {"ok": False, "note": "请输入股票代码"}
    cache_key = f"stock:{code}:{adjust}"
    cached = _cached(cache_key)
    if cached is not None:
        return cached
    if not config.MARKET_DATA_ENABLED:
        return {"ok": False, "note": "市场数据功能未启用"}
    ak = _import_ak()
    if ak is None:
        return {"ok": False, "note": "未安装 akshare，无法拉取行情"}
    try:
        df = ak.stock_zh_a_hist_em(symbol=code, period="daily", adjust=adjust)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "note": f"行情调用失败：{e}"}
    if df is None or "收盘" not in df.columns or "日期" not in df.columns:
        return {"ok": False, "note": "行情返回格式异常（缺「收盘/日期」列）"}
    df = df.tail(120)
    dates = [str(d) for d in df["日期"].tolist()]
    close = [float(x) for x in df["收盘"].tolist()]
    result = _analyze_stock(code, dates, close, adjust)
    _set_cache(cache_key, result)
    return result


def _analyze_stock(code: str, dates: list[str], close: list[float], adjust: str) -> dict:
    ma5 = ind.sma(close, 5)
    ma20 = ind.sma(close, 20)
    rsi14 = ind.rsi(close, 14)
    macd_line, macd_signal, macd_hist = ind.macd(close)
    rets = [r for r in ind.returns(close)[1:] if r is not None]
    recent = rets[-20:]
    vol20 = None
    if len(recent) >= 2:
        mean = sum(recent) / len(recent)
        vol20 = (sum((r - mean) ** 2 for r in recent) / (len(recent) - 1)) ** 0.5
    mom20 = ind.momentum(close, 20)[-1]
    slope = ind.trend_slope(close)

    last = close[-1]
    m5, m20 = ma5[-1], ma20[-1]
    trend = "上行" if (m5 is not None and m20 is not None and m5 > m20) else "下行/震荡"

    return {
        "ok": True, "code": code, "adjust": adjust,
        "dates": dates, "close": close,
        "ma5": [None if x is None else round(x, 2) for x in ma5],
        "ma20": [None if x is None else round(x, 2) for x in ma20],
        "rsi14": [None if x is None else round(x, 1) for x in rsi14],
        "macd": [None if x is None else round(x, 4) for x in macd_line],
        "macd_signal": [None if x is None else round(x, 4) for x in macd_signal],
        "macd_hist": [None if x is None else round(x, 4) for x in macd_hist],
        "summary": ind.summarize(close),
        "latest": {
            "close": round(last, 2),
            "ma5": round(m5, 2) if m5 is not None else None,
            "ma20": round(m20, 2) if m20 is not None else None,
            "rsi14": round(rsi14[-1], 1) if rsi14[-1] is not None else None,
            "momentum20": round(mom20 * 100, 2) if mom20 is not None else None,
            "volatility20": round(vol20 * 100, 2) if vol20 is not None else None,
            "trend": trend,
            "slope": round(slope, 4) if slope is not None else None,
        },
        "source": "东方财富（经 AKShare 聚合）",
    }
