"""インドネシア向け DemAdapter 実装 — Copernicus DEM GLO-30 COG を使用。

自前バケット (ap-northeast-1) からタイルを読み込む。
public バケットへのフォールバックは廃止済み (Issue #16)。

タイルの事前コピーは riverscope/scripts/copy_copernicus_dem.py を参照。

Note: rasterio / numpy / boto3 はコールドスタート削減のため load() 内で遅延 import する。
"""
from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np
    from rasterio.crs import CRS
    from rasterio.transform import Affine

from core.backend.interfaces.dem import DemAdapter
from providers.id.backend.sources import copernicus_dem

logger = logging.getLogger(__name__)

# 自前バケット設定 (ap-northeast-1)
_DEFAULT_OWN_BUCKET = "riverscope-data-dev"
_OWN_DEM_PREFIX = "id/dem/copernicus"

# /tmp タイルキャッシュ設定 (Lambda /tmp 512MB 対応)
_TMP_CACHE_DIR = "/tmp/copernicus_dem"
MAX_CACHE_FILES = 20


def _own_tile_uri(public_uri: str, own_bucket: str) -> str:
    """public URI を自前バケットの URI に変換する。

    例:
        s3://copernicus-dem-30m/.../Copernicus_DSM_COG_10_S07_00_E107_00_DEM.tif
        → s3://riverscope-data-dev/id/dem/copernicus/Copernicus_DSM_COG_10_S07_00_E107_00_DEM.tif
    """
    filename = public_uri.split("/")[-1]
    return f"s3://{own_bucket}/{_OWN_DEM_PREFIX}/{filename}"


class IdCopernicusDemAdapter(DemAdapter):
    """Copernicus DEM GLO-30 を使うインドネシア向け DemAdapter。

    自前バケット (ap-northeast-1) のみを使用する。
    タイルが存在しない場合 (海域など) はスキップする。

    Args:
        own_bucket: 自前 S3 バケット名。
                    環境変数 S3_BUCKET または デフォルト 'riverscope-data-dev'。
    """

    def __init__(
        self,
        own_bucket: str | None = None,
    ) -> None:
        self._own_bucket = own_bucket or os.environ.get("S3_BUCKET", _DEFAULT_OWN_BUCKET)

    def load(
        self,
        bbox: tuple[float, float, float, float],
    ) -> tuple[np.ndarray, Affine, CRS]:
        """bbox をカバーする Copernicus DEM タイルをマージして読み込む。

        自前バケットからのみ読み込む。タイルが存在しない場合はスキップ。

        Args:
            bbox: (west, south, east, north) の WGS84 座標。

        Returns:
            (dem, transform, crs)
            - dem: 標高配列 (2D float32)。NoData は 9999.0。
            - transform: アフィン変換。
            - crs: 座標参照系 (EPSG:4326)。

        Raises:
            FileNotFoundError: bbox に対応するタイルが1つも開けない場合。
        """
        # 遅延 import — cold start 削減 (rasterio/numpy は初回 DEM 操作時のみロード)
        import boto3
        import numpy as np
        import rasterio
        from rasterio.merge import merge
        from rasterio.session import AWSSession

        west, south, east, north = bbox
        tile_uris = copernicus_dem.tiles_for_bbox(bbox)

        if not tile_uris:
            raise FileNotFoundError(
                f"bbox {bbox} に対応する Copernicus DEM タイルがありません"
            )

        session = boto3.Session()
        aws_session = AWSSession(session, requester_pays=False)

        datasets: list[rasterio.DatasetReader] = []
        with rasterio.Env(aws_session):
            for public_uri in tile_uris:
                own_uri = _own_tile_uri(public_uri, self._own_bucket)
                ds = self._open_tile(own_uri)
                if ds is not None:
                    datasets.append(ds)

            if not datasets:
                raise FileNotFoundError(
                    f"Copernicus DEM タイルが1つも開けません: bbox={bbox}, "
                    f"試行タイル数={len(tile_uris)}"
                )

            try:
                merged, transform = merge(
                    datasets,
                    bounds=(west, south, east, north),
                    nodata=-9999.0,
                )
                crs = datasets[0].crs
            finally:
                for ds in datasets:
                    ds.close()

        data = merged[0].astype(np.float32)
        data = np.where(data <= -9998.0, 9999.0, data)
        return data, transform, crs

    def _tmp_cache_path(self, uri: str) -> str:
        """/tmp キャッシュパスを返す。"""
        filename = uri.split("/")[-1]
        return os.path.join(_TMP_CACHE_DIR, filename)

    def _ensure_cache_dir(self) -> None:
        """キャッシュディレクトリを作成し、LRU eviction を実行する。"""
        os.makedirs(_TMP_CACHE_DIR, exist_ok=True)
        try:
            files = sorted(
                [os.path.join(_TMP_CACHE_DIR, f) for f in os.listdir(_TMP_CACHE_DIR)],
                key=os.path.getmtime,
            )
            while len(files) >= MAX_CACHE_FILES:
                oldest = files.pop(0)
                os.remove(oldest)
                logger.debug(f"/tmp キャッシュ eviction: {oldest}")
        except OSError as e:
            logger.warning(f"/tmp キャッシュ eviction 失敗: {e}")

    def _open_tile(self, own_uri: str) -> rasterio.DatasetReader | None:
        """自前バケット → /tmp キャッシュの順でタイルを開く。

        タイルが見つからない場合 (海域など) は None を返す。

        Returns:
            DatasetReader または None (タイルが存在しない場合)。
        """
        import rasterio
        import rasterio.errors

        filename = own_uri.split("/")[-1]
        cache_path = self._tmp_cache_path(own_uri)

        # /tmp キャッシュヒット
        if os.path.exists(cache_path):
            try:
                ds = rasterio.open(cache_path)
                logger.debug(f"/tmp キャッシュヒット: {filename}")
                return ds
            except rasterio.errors.RasterioIOError:
                os.remove(cache_path)

        # 自前バケットから読み込み
        try:
            ds = rasterio.open(own_uri)
            logger.debug(f"自前バケットから読み込み: {own_uri}")
            return ds
        except rasterio.errors.RasterioIOError:
            # 海域など存在しないタイルはスキップ
            logger.debug(f"タイルが存在しません (スキップ): {own_uri}")
            return None
