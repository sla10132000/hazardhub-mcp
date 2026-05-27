"""Copernicus DEM COG (GLO-30) クライアント — インドネシア向け DEM タイル取得。

Copernicus DEM は 1°×1° タイルに分割された 30m 解像度グローバル DEM。
S3 バケット: copernicus-dem-30m (public / anonymous アクセス可能)

タイル命名規則:
  Copernicus_DSM_COG_10_{LAT}_{LON}_DEM/Copernicus_DSM_COG_10_{LAT}_{LON}_DEM.tif
  LAT: S07_00 (南緯 7°), N01_00 (北緯 1°) — 2 桁ゼロ埋め
  LON: E107_00 (東経 107°) — 3 桁ゼロ埋め
"""
from __future__ import annotations

import logging
import math

logger = logging.getLogger(__name__)

BUCKET = "copernicus-dem-30m"


def tile_path(lat_deg: int, lon_deg: int) -> str:
    """1°×1° タイルの S3 URI を返す。

    Args:
        lat_deg: タイル左下緯度の floor 値 (例: -7 は南緯 7°〜6° のタイル)。
                 負値 = 南半球 (S)、正値 = 北半球 (N)。
        lon_deg: タイル左下経度の floor 値 (例: 107 は東経 107°〜108° のタイル)。

    Returns:
        S3 URI 文字列。例:
          s3://copernicus-dem-30m/Copernicus_DSM_COG_10_S07_00_E107_00_DEM/
          Copernicus_DSM_COG_10_S07_00_E107_00_DEM.tif

    Examples:
        >>> tile_path(-7, 107)
        's3://copernicus-dem-30m/Copernicus_DSM_COG_10_S07_00_E107_00_DEM/Copernicus_DSM_COG_10_S07_00_E107_00_DEM.tif'
        >>> tile_path(1, 110)
        's3://copernicus-dem-30m/Copernicus_DSM_COG_10_N01_00_E110_00_DEM/Copernicus_DSM_COG_10_N01_00_E110_00_DEM.tif'
    """
    if lat_deg < 0:
        lat_str = f"S{abs(lat_deg):02d}_00"
    else:
        lat_str = f"N{lat_deg:02d}_00"

    # 経度は現状 East のみ (インドネシアは東経 95°〜141°)
    lon_str = f"E{lon_deg:03d}_00"

    name = f"Copernicus_DSM_COG_10_{lat_str}_{lon_str}_DEM"
    return f"s3://{BUCKET}/{name}/{name}.tif"


def tiles_for_bbox(bbox: tuple[float, float, float, float]) -> list[str]:
    """bbox をカバーする全タイルの S3 URI リストを返す。

    Args:
        bbox: (west, south, east, north) の WGS84 座標。

    Returns:
        bbox に重なる 1°×1° タイルの S3 URI リスト。
        インドネシアの範囲 (経度 95°〜141°、緯度 -11°〜6°) を想定しているが、
        任意の bbox に対して正しく動作する。
    """
    west, south, east, north = bbox

    lat_start = math.floor(south)
    lat_end = math.ceil(north) - 1  # ceil-1 = north を含む最後のタイル開始点
    lon_start = math.floor(west)
    lon_end = math.ceil(east) - 1

    paths: list[str] = []
    for lat in range(lat_start, lat_end + 1):
        for lon in range(lon_start, lon_end + 1):
            paths.append(tile_path(lat, lon))

    logger.debug(
        f"bbox {bbox} に対して {len(paths)} タイルを生成: "
        f"lat {lat_start}..{lat_end}, lon {lon_start}..{lon_end}"
    )
    return paths
