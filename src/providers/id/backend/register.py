"""ID Adapter 自動登録。

このモジュールを import するとインドネシアの CountryContext が Registry に登録される。
"""
from __future__ import annotations

from core.backend.context import CountryContext
from core.backend.registry import register
from providers.id.backend.adapters.dem import IdCopernicusDemAdapter
from providers.id.backend.adapters.geocoder import IdGeocoderAdapter
from providers.id.backend.adapters.hazard import IdThinkHazardAdapter

register(
    CountryContext(
        country="id",
        dem=IdCopernicusDemAdapter(),
        geocoder=IdGeocoderAdapter(),
        hazard=IdThinkHazardAdapter(),
    )
)
