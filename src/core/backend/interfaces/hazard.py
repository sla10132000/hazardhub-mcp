"""HazardAdapter ABC — ハザードデータ取得の抽象インターフェース。"""
from __future__ import annotations

from abc import ABC, abstractmethod


class HazardAdapter(ABC):
    """ハザードデータ取得の抽象インターフェース。

    各国・各データソースはこの ABC を実装してハザードデータを提供する。
    """

    @abstractmethod
    async def get_flood_risk(self, lat: float, lon: float) -> dict:
        """洪水リスクを取得する。

        Returns:
            {
                "level": str,          # "low" | "medium" | "high" | "unknown"
                "source": str,
                "available": bool,
                ...                    # 実装固有の追加フィールド
            }
        """
        ...

    @abstractmethod
    async def get_landslide_risk(self, lat: float, lon: float) -> dict:
        """土砂災害リスクを取得する。"""
        ...

    @abstractmethod
    async def get_tsunami_risk(self, lat: float, lon: float) -> dict:
        """津波リスクを取得する。"""
        ...

    @abstractmethod
    async def get_ground_risk(self, lat: float, lon: float) -> dict:
        """地盤リスクを取得する。"""
        ...

    async def get_storm_surge_risk(self, lat: float, lon: float) -> dict:
        """高潮リスクを取得する。デフォルト: データなし。

        高潮データを持つ国 (PH など) はオーバーライドすること。
        """
        return {"available": False, "level": "unknown", "source": ""}
