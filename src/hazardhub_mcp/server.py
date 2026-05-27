"""インドネシア ハザードリスク MCP サーバー。

ツール:
  - get_hazard_report: 座標または住所からハザードリスクレポートを返す
  - geocode_indonesia: インドネシア国内住所を緯度経度に変換する

起動:
  uv run hazardhub-mcp
"""
from __future__ import annotations

import logging
import os

from fastmcp import FastMCP

from hazardhub_mcp.bootstrap import setup

# ログ設定
_log_level = os.environ.get("HAZARDHUB_MCP_LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, _log_level, logging.INFO))
logger = logging.getLogger(__name__)

# Registry に id CountryContext を登録
setup()

mcp = FastMCP("hazardhub")

# インドネシアの概略 bounding box (緩め)
_ID_BBOX = {"west": 94.0, "east": 142.0, "south": -12.0, "north": 7.0}


def _is_out_of_indonesia(lat: float, lon: float) -> bool:
    return not (
        _ID_BBOX["south"] <= lat <= _ID_BBOX["north"]
        and _ID_BBOX["west"] <= lon <= _ID_BBOX["east"]
    )


@mcp.tool()
async def get_hazard_report(
    lat: float | None = None,
    lon: float | None = None,
    address: str | None = None,
) -> dict:
    """インドネシアのハザードリスクを返す。

    入力は以下のいずれか (排他):
      - `lat` と `lon` のペア (WGS84 十進度)
      - `address` (例: "Jakarta", "Bandung, West Java")

    Returns:
        {
            "input": {"mode": "coordinates"|"address", "address": str|None},
            "resolved": {
                "latitude": float,
                "longitude": float,
                "display_name": str|None,
                "source": "user"|"locationiq",
            },
            "flood_risk": {...},
            "landslide_risk": {...},
            "tsunami_risk": {...},
            "ground_risk": {...},
            "risk_summary": {...},
        }
    """
    from core.backend.registry import get_context
    from core.backend.usecases.hazard_report import HazardReportUseCase

    # --- 入力バリデーション ---
    has_coords = lat is not None or lon is not None
    has_address = address is not None

    if not has_coords and not has_address:
        raise ValueError("lat/lon か address のどちらかを指定してください")

    if has_coords and has_address:
        raise ValueError("lat/lon と address は排他です。どちらか一方のみ指定してください")

    if has_coords:
        if lat is None or lon is None:
            raise ValueError("lat と lon はペアで指定してください")

    # --- 座標解決 ---
    ctx = get_context("id")

    if has_address:
        # API キー未設定チェック
        from core.backend.sources.locationiq import _get_api_key
        if not _get_api_key():
            return {
                "error": "geocoder not configured",
                "detail": "LOCATIONIQ_API_KEY が未設定です。座標 (lat/lon) を直接指定するか、環境変数を設定してください。",
                "available": False,
            }

        geo = await ctx.geocoder.geocode(address)
        if geo is None:
            return {
                "error": "address not found",
                "detail": f"{address!r} の座標が見つかりませんでした。住所を確認するか lat/lon を直接指定してください。",
                "available": False,
            }
        resolved_lat = geo["latitude"]
        resolved_lon = geo["longitude"]
        resolved = {
            "latitude": resolved_lat,
            "longitude": resolved_lon,
            "display_name": geo.get("display_name"),
            "source": "locationiq",
        }
        input_meta = {"mode": "address", "address": address}
    else:
        resolved_lat = lat
        resolved_lon = lon
        resolved = {
            "latitude": resolved_lat,
            "longitude": resolved_lon,
            "display_name": None,
            "source": "user",
        }
        input_meta = {"mode": "coordinates", "address": None}

    # --- 座標範囲チェック ---
    out_of_country = _is_out_of_indonesia(resolved_lat, resolved_lon)
    if out_of_country:
        logger.warning(
            "座標がインドネシア領域外: lat=%.4f, lon=%.4f", resolved_lat, resolved_lon
        )

    # --- ハザードレポート取得 ---
    try:
        usecase = HazardReportUseCase(ctx.hazard)
        report = await usecase.fetch_all(resolved_lat, resolved_lon)
    except Exception as e:
        logger.error("HazardReportUseCase.fetch_all 失敗: %s", e)
        return {
            "error": "hazard_fetch_failed",
            "detail": str(e),
            "available": False,
        }

    result = {
        "input": input_meta,
        "resolved": resolved,
        **report,
    }
    if out_of_country:
        result["out_of_country"] = True
        result["warning"] = "座標がインドネシア領域外です。結果の精度が低い可能性があります。"

    return result


@mcp.tool()
async def geocode_indonesia(address: str) -> dict | None:
    """インドネシア国内住所を緯度経度に変換する (LocationIQ)。

    Args:
        address: 住所または地名 (例: "Jakarta", "Bali", "Surabaya, East Java")。

    Returns:
        {"latitude": float, "longitude": float, "display_name": str}
        または None (住所が見つからない場合)。
        API キー未設定時は {"error": "geocoder not configured", ...}。
    """
    from core.backend.sources.locationiq import _get_api_key
    from core.backend.registry import get_context

    if not _get_api_key():
        return {
            "error": "geocoder not configured",
            "detail": "LOCATIONIQ_API_KEY が未設定です。.mcp.json の env セクションに設定してください。",
            "available": False,
        }

    ctx = get_context("id")
    result = await ctx.geocoder.geocode(address)
    return result


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
