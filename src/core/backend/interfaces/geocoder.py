"""GeocoderAdapter ABC — ジオコーディングの抽象インターフェース。"""
from __future__ import annotations

from abc import ABC, abstractmethod


class GeocoderAdapter(ABC):
    """住所→緯度経度変換の抽象インターフェース。"""

    @abstractmethod
    async def geocode(self, address: str) -> dict | None:
        """住所を緯度経度に変換する。

        Args:
            address: 住所文字列。

        Returns:
            {"latitude": float, "longitude": float, "display_name": str} or None (失敗時)
        """
        ...
