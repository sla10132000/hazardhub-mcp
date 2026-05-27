"""共通ジオメトリ型。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BBox:
    """地理的バウンディングボックス (WGS84)。"""

    west: float
    south: float
    east: float
    north: float

    def as_tuple(self) -> tuple[float, float, float, float]:
        """(west, south, east, north) タプルを返す。"""
        return (self.west, self.south, self.east, self.north)

    @classmethod
    def from_tuple(cls, t: tuple[float, float, float, float]) -> "BBox":
        return cls(west=t[0], south=t[1], east=t[2], north=t[3])


@dataclass(frozen=True)
class Point:
    """地理座標点 (WGS84)。"""

    lat: float
    lng: float
