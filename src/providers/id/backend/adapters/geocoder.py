"""インドネシア向け GeocoderAdapter 実装 — LocationIQ を使用。"""
from __future__ import annotations

from core.backend.interfaces.geocoder import GeocoderAdapter
from providers.id.backend.sources import locationiq


class IdGeocoderAdapter(GeocoderAdapter):
    """インドネシア向け GeocoderAdapter — LocationIQ を使用。"""

    async def geocode(self, address: str) -> dict | None:
        return await locationiq.geocode(address)
