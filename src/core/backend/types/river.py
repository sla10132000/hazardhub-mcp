"""河川・浸水共通型。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np


@dataclass
class RiverInfo:
    """河川情報 (汎用)。

    Attributes:
        id:            河川 ID
        name:          河川名
        bbox:          バウンディングボックス (west, south, east, north)
        center:        中心座標 (lat, lng)
        zoom:          推奨ズームレベル
        warning_level: はん濫注意水位 (m)
        danger_level:  はん濫危険水位 (m)
        levee_height:  堤防高 (m)
    """

    id: str
    name: str
    bbox: tuple[float, float, float, float]
    center: tuple[float, float]
    zoom: int
    warning_level: float
    danger_level: float
    levee_height: float


@dataclass
class WaterLevelData:
    """水位観測データ。

    Attributes:
        station_id:      観測所 ID
        water_level:     基準面換算済み水位 (m)
        water_level_raw: 観測所基準の生水位 (m)
        timestamp:       観測時刻
        status:          水位ステータス ("normal" | "warning" | "danger" | "overflow")
        change_10min:    10分間水位変化 (m)
        change_1hr:      1時間水位変化 (m)
    """

    station_id: str
    water_level: float
    water_level_raw: float
    timestamp: datetime
    status: str
    change_10min: float
    change_1hr: float


@dataclass
class FloodStats:
    """浸水統計。"""

    flood_area_km2: float
    max_depth_m: float
    avg_depth_m: float
    affected_cells: int


@dataclass
class FloodResult:
    """浸水計算結果。"""

    flood_mask: np.ndarray  # 浸水域バイナリマスク (bool)
    flood_depth: np.ndarray  # 浸水深 (m, 非負)
    stats: FloodStats
