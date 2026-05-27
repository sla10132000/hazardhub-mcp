"""CountryContext — 国ごとの Adapter セット (DI コンテナ)。"""
from __future__ import annotations

from dataclasses import dataclass

from core.backend.interfaces.dem import DemAdapter
from core.backend.interfaces.geocoder import GeocoderAdapter
from core.backend.interfaces.hazard import HazardAdapter


@dataclass(frozen=True)
class CountryContext:
    """ある国の Adapter 一式を保持する DI コンテナ。

    Attributes:
        country: ISO 3166-1 alpha-2 国コード (例: "jp", "id")。
        dem: DEM (標高データ) 取得 Adapter。
        geocoder: ジオコーダー Adapter。
        hazard: ハザードデータ取得 Adapter。
    """

    country: str
    dem: DemAdapter
    geocoder: GeocoderAdapter
    hazard: HazardAdapter
