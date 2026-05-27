"""LocationIQ インドネシア向けジオコーダークライアント。

countrycodes=id を指定してインドネシア国内に絞り込む。
"""
from __future__ import annotations

from core.backend.sources.locationiq import geocode as _geocode


async def geocode(address: str) -> dict | None:
    """住所文字列をインドネシア国内で緯度経度に変換する。"""
    return await _geocode(address, country_code="id")
