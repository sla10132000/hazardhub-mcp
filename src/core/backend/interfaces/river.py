"""RiverAdapter ABC — 河川水位データ取得の抽象インターフェース。"""
from __future__ import annotations

from abc import ABC, abstractmethod

from core.backend.types.river import RiverInfo, WaterLevelData


class RiverAdapter(ABC):
    """河川水位データ取得の抽象インターフェース。"""

    @abstractmethod
    async def get_current_level(self, river_info: RiverInfo) -> WaterLevelData:
        """指定河川の最新水位を取得する。"""
        ...

    @abstractmethod
    async def get_history(
        self,
        river_info: RiverInfo,
        hours: int = 24,
    ) -> list[WaterLevelData]:
        """過去 hours 時間分の水位履歴を返す (昇順)。"""
        ...
