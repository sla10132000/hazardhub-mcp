"""server.py ツール関数のユニットテスト。アダプターはモック化する。"""
from __future__ import annotations

import sys
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# bootstrap を先に実行して registry を初期化
from hazardhub_mcp.bootstrap import setup
setup()

from hazardhub_mcp.server import get_hazard_report, geocode_indonesia


MOCK_HAZARD_REPORT = {
    "flood_risk":     {"level": "high",    "source": "ThinkHazard!", "available": True},
    "landslide_risk": {"level": "medium",  "source": "ThinkHazard!", "available": True},
    "tsunami_risk":   {"level": "low",     "source": "ThinkHazard!", "available": True},
    "ground_risk":    {"level": "high",    "source": "USGS FDSN",    "available": True},
    "risk_summary": {
        "overall_level": "high",
        "levels": {"flood": "high", "landslide": "medium", "tsunami": "low", "ground": "high"},
        "unavailable_count": 0,
        "has_partial_data": False,
        "disclaimer": "本情報は参考情報です。",
    },
}

MOCK_GEO = {
    "latitude": -6.2088,
    "longitude": 106.8456,
    "display_name": "Jakarta, Indonesia",
}


def _mock_usecase():
    uc = MagicMock()
    uc.fetch_all = AsyncMock(return_value=MOCK_HAZARD_REPORT)
    return uc


def _mock_geocoder(result=MOCK_GEO):
    geo = MagicMock()
    geo.geocode = AsyncMock(return_value=result)
    return geo


# ---- get_hazard_report: 座標モード ----

@pytest.mark.asyncio
async def test_coordinates_mode():
    with patch("hazardhub_mcp.server.HazardReportUseCase", return_value=_mock_usecase()):
        result = await get_hazard_report(lat=-6.2088, lon=106.8456)

    assert result["input"]["mode"] == "coordinates"
    assert result["resolved"]["source"] == "user"
    assert result["resolved"]["latitude"] == -6.2088
    assert "flood_risk" in result
    assert "risk_summary" in result
    assert "out_of_country" not in result


@pytest.mark.asyncio
async def test_coordinates_out_of_indonesia():
    with patch("hazardhub_mcp.server.HazardReportUseCase", return_value=_mock_usecase()):
        result = await get_hazard_report(lat=35.0, lon=139.0)

    assert result.get("out_of_country") is True
    assert "warning" in result


# ---- get_hazard_report: 住所モード ----

@pytest.mark.asyncio
async def test_address_mode():
    with (
        patch("hazardhub_mcp.server.HazardReportUseCase", return_value=_mock_usecase()),
        patch("core.backend.sources.locationiq._get_api_key", return_value="fake-key"),
        patch("core.backend.registry.get_context") as mock_ctx,
    ):
        ctx = MagicMock()
        ctx.geocoder = _mock_geocoder()
        ctx.hazard = MagicMock()
        mock_ctx.return_value = ctx

        result = await get_hazard_report(address="Jakarta")

    assert result["input"]["mode"] == "address"
    assert result["input"]["address"] == "Jakarta"
    assert result["resolved"]["source"] == "locationiq"
    assert result["resolved"]["display_name"] == "Jakarta, Indonesia"
    assert "flood_risk" in result


@pytest.mark.asyncio
async def test_address_not_found():
    with (
        patch("core.backend.sources.locationiq._get_api_key", return_value="fake-key"),
        patch("core.backend.registry.get_context") as mock_ctx,
    ):
        ctx = MagicMock()
        ctx.geocoder = _mock_geocoder(result=None)
        mock_ctx.return_value = ctx

        result = await get_hazard_report(address="NowhereXYZ")

    assert result["error"] == "address not found"
    assert result["available"] is False


@pytest.mark.asyncio
async def test_address_no_api_key():
    with patch("core.backend.sources.locationiq._get_api_key", return_value=None):
        result = await get_hazard_report(address="Jakarta")

    assert result["error"] == "geocoder not configured"
    assert result["available"] is False


# ---- get_hazard_report: バリデーション ----

@pytest.mark.asyncio
async def test_no_input_raises():
    with pytest.raises(ValueError, match="lat/lon か address"):
        await get_hazard_report()


@pytest.mark.asyncio
async def test_both_coords_and_address_raises():
    with pytest.raises(ValueError, match="排他"):
        await get_hazard_report(lat=-6.2088, lon=106.8456, address="Jakarta")


@pytest.mark.asyncio
async def test_partial_coords_raises():
    with pytest.raises(ValueError, match="ペアで指定"):
        await get_hazard_report(lat=-6.2088)


@pytest.mark.asyncio
async def test_partial_coords_lon_only_raises():
    with pytest.raises(ValueError, match="ペアで指定"):
        await get_hazard_report(lon=106.8456)


# ---- geocode_indonesia ----

@pytest.mark.asyncio
async def test_geocode_indonesia_ok():
    with (
        patch("core.backend.sources.locationiq._get_api_key", return_value="fake-key"),
        patch("core.backend.registry.get_context") as mock_ctx,
    ):
        ctx = MagicMock()
        ctx.geocoder = _mock_geocoder()
        mock_ctx.return_value = ctx

        result = await geocode_indonesia("Jakarta")

    assert result is not None
    assert result["latitude"] == pytest.approx(-6.2088)
    assert result["longitude"] == pytest.approx(106.8456)


@pytest.mark.asyncio
async def test_geocode_indonesia_no_api_key():
    with patch("core.backend.sources.locationiq._get_api_key", return_value=None):
        result = await geocode_indonesia("Jakarta")

    assert result["error"] == "geocoder not configured"
    assert result["available"] is False
