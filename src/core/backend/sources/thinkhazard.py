"""ThinkHazard! (GFDRR/World Bank) API クライアント。

行政区分 (admin2 > admin1 > admin0) のリスクレベルを取得する。
逆ジオコーディング結果の行政区分名から division code を解決し、
最も細かい粒度のリスクを返す。

API:
    Report: https://thinkhazard.org/en/report/{division_code}.json
    Search: https://thinkhazard.org/en/administrativedivision?q={query}
認証: 不要 (公開 API)

リスクレベル:
    HIG / MED / LOW / VLO → high / medium / low / low
    no-data → unknown
"""
from __future__ import annotations

import logging

import httpx
from cachetools import TTLCache

logger = logging.getLogger(__name__)

# ThinkHazard! 国コード (GAUL admin0 division code)
COUNTRY_DIV_CODES: dict[str, int] = {
    "id": 116,  # Indonesia
    "ph": 196,  # Philippines
    "vn": 264,  # Vietnam
    "th": 240,  # Thailand
    "my": 153,  # Malaysia
    "kh": 44,   # Cambodia
    "mm": 171,  # Myanmar
}

# ThinkHazard mnemonic → 対応ハザード種別
# 洪水は FL (river) / UF (urban) / CF (coastal) の最大値を使用
_HAZARD_MNEMONIC_MAP: dict[str, list[str]] = {
    "flood":     ["FL", "UF", "CF"],
    "landslide": ["LS"],
    "tsunami":   ["TS"],
    "ground":    ["EQ"],     # 地盤リスクは地震 PGA ベースで代替
    "earthquake": ["EQ"],
    "volcano":   ["VA"],
    "typhoon":   ["CY"],
}

# ThinkHazard レベル → 内部 RiskLevel 文字列
_LEVEL_MAP: dict[str, str] = {
    "HIG":     "high",
    "MED":     "medium",
    "LOW":     "low",
    "VLO":     "low",
    "no-data": "unknown",
}

_LEVEL_RANK = {"high": 3, "medium": 2, "low": 1, "unknown": 0}

_BASE_URL = "https://thinkhazard.org/en/report"
_SEARCH_URL = "https://thinkhazard.org/en/administrativedivision"
_TIMEOUT = 5.0

# division_code → {mnemonic: level} をキャッシュ (TTL 1時間)
_hazard_cache: TTLCache[int, dict[str, str]] = TTLCache(maxsize=500, ttl=3600)

# 検索クエリ → division_code をキャッシュ (TTL 24時間)
_div_cache: TTLCache[str, int | None] = TTLCache(maxsize=1000, ttl=86400)


async def _fetch_hazards(div_code: int) -> dict[str, str]:
    """ThinkHazard! から指定 division の全ハザードリスクを取得する。"""
    if div_code in _hazard_cache:
        return _hazard_cache[div_code]

    url = f"{_BASE_URL}/{div_code}.json"

    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()

    result: dict[str, str] = {}
    for item in data:
        mnemonic = item["hazardtype"]["mnemonic"]
        level_mnemonic = item["hazardlevel"]["mnemonic"]
        result[mnemonic] = _LEVEL_MAP.get(level_mnemonic, "unknown")

    _hazard_cache[div_code] = result
    return result


async def _search_division(query: str, country: str) -> int | None:
    """ThinkHazard! の行政区分検索 API で division code を取得する。

    Args:
        query: 検索文字列 (例: "North Jakarta", "Bali")。
        country: 2文字の国コード。結果を絞り込む。

    Returns:
        division code (int) または None (見つからない場合)。
    """
    cache_key = f"{country}|{query}"
    if cache_key in _div_cache:
        return _div_cache[cache_key]

    # 国名の英語表記 (検索結果のフィルタリング用)
    country_names: dict[str, str] = {
        "id": "Indonesia", "ph": "Philippines", "vn": "Vietnam",
        "th": "Thailand", "my": "Malaysia", "kh": "Cambodia", "mm": "Myanmar",
    }
    expected_country = country_names.get(country, "")

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(_SEARCH_URL, params={"q": query})
            resp.raise_for_status()
            data = resp.json()
    except Exception as e:
        logger.warning("ThinkHazard! search 失敗: query=%r, %s", query, e)
        _div_cache[cache_key] = None
        return None

    candidates = data.get("data", [])

    # 対象国の結果のみフィルタリングし、admin2 > admin1 を優先
    for item in candidates:
        if item.get("admin0") == expected_country:
            _div_cache[cache_key] = item["code"]
            return item["code"]

    _div_cache[cache_key] = None
    return None


async def get_risk(country: str, hazard_type: str, admin2: str | None = None, admin1: str | None = None) -> str:
    """指定ハザード種別のリスクレベルを返す。

    admin2/admin1 が指定された場合、行政区分検索で division code を解決し、
    より細かい粒度のリスクを返す。見つからなければ国レベルにフォールバック。

    Args:
        country: 2文字の国コード。
        hazard_type: "flood" | "landslide" | "tsunami" | "ground" など。
        admin2: 行政区分レベル2 (例: "North Jakarta")。
        admin1: 行政区分レベル1 (例: "Java")。

    Returns:
        "high" | "medium" | "low" | "unknown"
    """
    mnemonics = _HAZARD_MNEMONIC_MAP.get(hazard_type)
    if not mnemonics:
        logger.warning("未知のハザード種別: %s", hazard_type)
        return "unknown"

    # 行政区分レベルで division code を解決 (admin2 → admin1 → admin0 の順)
    div_code = None
    if admin2:
        div_code = await _search_division(admin2, country)
    if div_code is None and admin1:
        div_code = await _search_division(admin1, country)
    if div_code is None:
        div_code = COUNTRY_DIV_CODES.get(country)

    if div_code is None:
        logger.warning("ThinkHazard! 未対応の国: %s", country)
        return "unknown"

    try:
        hazards = await _fetch_hazards(div_code)
    except Exception as e:
        logger.warning("ThinkHazard! 取得失敗 div_code=%s: %s", div_code, e)
        return "unknown"

    # 複数 mnemonic がある場合 (flood = FL/UF/CF) は最大値を返す
    levels = [hazards.get(m, "unknown") for m in mnemonics]
    best = max(levels, key=lambda l: _LEVEL_RANK.get(l, 0))
    return best
