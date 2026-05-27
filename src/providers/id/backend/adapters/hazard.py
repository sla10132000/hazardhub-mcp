"""インドネシア向け HazardAdapter 実装 — ThinkHazard! + USGS を使用。

データソース:
  - 洪水・土砂崩れ・津波: ThinkHazard! (GFDRR/World Bank) - 国レベル
  - 地震 (ground_risk): USGS FDSN Earthquake Catalog

Note:
    inaRISK (BNPB) はデータ品質に問題があるため ThinkHazard! に移行。
    hazardatlas Lambda は rasterio なしのため worldbank_landslide COG は使用不可。
"""
from __future__ import annotations

from core.backend.adapters.thinkhazard_hazard import ThinkHazardHazardAdapter
from core.backend.sources import usgs_earthquake


class IdThinkHazardAdapter(ThinkHazardHazardAdapter):
    """インドネシア向け HazardAdapter — ThinkHazard! + USGS を使用。"""

    _COUNTRY = "id"

    async def get_ground_risk(self, lat: float, lon: float) -> dict:
        return await usgs_earthquake.get_earthquake_risk(lat, lon)
