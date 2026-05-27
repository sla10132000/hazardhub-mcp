"""LocationIQ ジオコーダークライアント (Nominatim 互換 API)。

LocationIQ は OSM データをベースにした商用ジオコーディングサービス。

API Key: 環境変数 LOCATIONIQ_API_KEY
API docs: https://locationiq.com/docs

Vendor note: hazardhub 版は AWS SSM から API Key を取得するが、
ローカル MCP サーバー用に環境変数から取得するよう書き換え済み。
"""
from __future__ import annotations

import logging
import os

import httpx
from cachetools import TTLCache

logger = logging.getLogger(__name__)

_SEARCH_URL = "https://us1.locationiq.com/v1/search"
_REVERSE_URL = "https://us1.locationiq.com/v1/reverse"
_TIMEOUT = 5.0

# API Key を 1 時間キャッシュ
_token_cache: TTLCache[str, str] = TTLCache(maxsize=1, ttl=3600)


def _get_api_key() -> str | None:
    """環境変数 LOCATIONIQ_API_KEY から API Key を取得する。"""
    if "key" in _token_cache:
        return _token_cache["key"]
    key = os.environ.get("LOCATIONIQ_API_KEY")
    if not key:
        logger.warning("LOCATIONIQ_API_KEY が未設定です。住所検索は無効になります。")
        return None
    _token_cache["key"] = key
    return key


async def geocode(address: str, country_code: str) -> dict | None:
    """住所文字列を緯度経度に変換する。

    Args:
        address: 住所または地名。
        country_code: ISO 3166-1 alpha-2 国コード (例: "id")。

    Returns:
        {"latitude": float, "longitude": float, "display_name": str}
        または None (結果なし / エラー時)。
    """
    api_key = _get_api_key()
    if not api_key:
        return None

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(
                _SEARCH_URL,
                params={
                    "key": api_key,
                    "q": address,
                    "countrycodes": country_code,
                    "format": "json",
                    "limit": 1,
                },
            )
            resp.raise_for_status()
            data = resp.json()

    except httpx.HTTPStatusError as e:
        logger.warning(
            "LocationIQ HTTP %d: %r (country=%s)",
            e.response.status_code,
            address,
            country_code,
        )
        return None
    except httpx.HTTPError as e:
        logger.warning("LocationIQ HTTP エラー: %s", e)
        return None
    except Exception as e:
        logger.error("LocationIQ ジオコーディング失敗: %s", e)
        return None

    if not data or not isinstance(data, list):
        logger.warning("LocationIQ 結果なし: %r (country=%s)", address, country_code)
        return None

    first = data[0]
    try:
        return {
            "latitude": float(first["lat"]),
            "longitude": float(first["lon"]),
            "display_name": first.get("display_name", address),
        }
    except (KeyError, ValueError, TypeError) as e:
        logger.warning("LocationIQ レスポンスのパース失敗: %s, data=%r", e, first)
        return None


async def reverse_geocode(lat: float, lng: float, language: str | None = None) -> dict:
    """緯度経度から表示名・行政区分を返す。

    Args:
        lat: 緯度 (WGS84)。
        lng: 経度 (WGS84)。
        language: 応答言語 (ISO 639-1, 例: "id", "en")。None でデフォルト (英語)。

    Returns:
        {"display_name": str, "admin1": str|None, "admin2": str|None, "country": str|None}
        失敗時は display_name のみ "lat, lng" 形式で返す。
    """
    api_key = _get_api_key()
    if not api_key:
        return _fallback(lat, lng)

    params: dict[str, str | float] = {
        "key": api_key,
        "lat": lat,
        "lon": lng,
        "format": "json",
    }
    if language:
        params["accept-language"] = language

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(
                _REVERSE_URL,
                params=params,
            )
            resp.raise_for_status()
            data = resp.json()

    except httpx.HTTPStatusError as e:
        logger.warning(
            "LocationIQ reverse HTTP %d: lat=%s lng=%s",
            e.response.status_code,
            lat,
            lng,
        )
        return _fallback(lat, lng)
    except Exception as e:
        logger.warning("LocationIQ reverse error: %s", e)
        return _fallback(lat, lng)

    address = data.get("address", {})
    display_name = data.get("display_name") or f"{lat:.4f}, {lng:.4f}"

    admin1 = (
        address.get("state")
        or address.get("province")
        or address.get("region")
        or None
    )
    admin2 = (
        address.get("county")
        or address.get("city")
        or address.get("municipality")
        or None
    )
    country = address.get("country") or None

    return {
        "display_name": display_name,
        "admin1": admin1,
        "admin2": admin2,
        "country": country,
    }


def _fallback(lat: float, lng: float) -> dict:
    return {
        "display_name": f"{lat:.4f}, {lng:.4f}",
        "admin1": None,
        "admin2": None,
        "country": None,
    }
