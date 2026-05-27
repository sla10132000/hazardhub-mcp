"""World Bank / GFDRR グローバル土砂崩れハザード COG クライアント。

ThinkHazard! ランク付き土砂崩れハザードラスター (LS_TH_COG.tif) から
指定座標のリスクレベルを読み取る。

データソース:
    World Bank GFDRR Global Landslide Hazard Map
    https://datacatalog.worldbank.org/search/dataset/0037584
    ライセンス: CC BY-NC 4.0

ピクセル値マッピング:
    1 → VLO (Very Low)  → "low"
    2 → LOW             → "low"
    3 → MED             → "medium"
    4 → HIG             → "high"
    その他               → "unknown"

解像度: 約 1km / ピクセル (グローバルカバレッジ)
COG フォーマットのため HTTP range request で点クエリが可能。
"""
from __future__ import annotations

import logging

import numpy as np
import rasterio
from cachetools import TTLCache

logger = logging.getLogger(__name__)

_LS_TH_COG_URL = (
    "https://datacatalogfiles.worldbank.org"
    "/ddh-published/0037584/DR0045417/LS_TH_COG.tif"
)
_SOURCE = "World Bank GFDRR Landslide Hazard (LS_TH_COG)"

# ピクセル値 → リスクレベル (ThinkHazard! ランク)
_VALUE_MAP: dict[int, str] = {
    1: "low",     # VLO
    2: "low",     # LOW
    3: "medium",  # MED
    4: "high",    # HIG
}

# 座標を 0.1 度グリッドでキャッシュ (TTL 24時間)
_CACHE: TTLCache = TTLCache(maxsize=512, ttl=86400)


def _cache_key(lat: float, lon: float) -> str:
    return f"{round(lat, 1)},{round(lon, 1)}"


def _read_value(lat: float, lon: float) -> int | None:
    """COG から指定座標のピクセル値を読む。

    GDAL vsicurl を使って HTTP range request でタイルのみ取得。
    全ファイルのダウンロードは不要。
    """
    url = f"/vsicurl/{_LS_TH_COG_URL}"
    try:
        with rasterio.Env(
            GDAL_HTTP_MAX_RETRY="3",
            GDAL_HTTP_RETRY_DELAY="1",
            CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
        ):
            with rasterio.open(url) as ds:
                row, col = ds.index(lon, lat)
                if row < 0 or col < 0 or row >= ds.height or col >= ds.width:
                    return None
                window = rasterio.windows.Window(col, row, 1, 1)
                data = ds.read(1, window=window)
                val = int(data[0][0])
                # nodata チェック
                if ds.nodata is not None and val == int(ds.nodata):
                    return None
                return val
    except Exception as e:
        logger.warning(f"World Bank LS COG 読み取り失敗: lat={lat}, lon={lon}: {e}")
        return None


async def get_landslide_risk(lat: float, lon: float) -> dict:
    """指定座標の土砂崩れリスクを返す。

    Args:
        lat: 緯度
        lon: 経度

    Returns:
        {
            "level":     "low" | "medium" | "high" | "unknown",
            "source":    str,
            "available": bool,
        }
    """
    key = _cache_key(lat, lon)
    if key in _CACHE:
        return _CACHE[key]

    val = _read_value(lat, lon)
    if val is None:
        result = {"level": "unknown", "source": _SOURCE, "available": False}
    else:
        level = _VALUE_MAP.get(val, "unknown")
        result = {
            "level": level,
            "source": _SOURCE,
            "available": level != "unknown",
            "raw_value": val,
        }

    _CACHE[key] = result
    return result
