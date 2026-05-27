"""DemAdapter ABC — DEM (標高データ) 取得の抽象インターフェース。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np
    from rasterio.crs import CRS
    from rasterio.transform import Affine


class DemAdapter(ABC):
    """DEM (Digital Elevation Model) 取得の抽象インターフェース。"""

    @abstractmethod
    def load(
        self,
        bbox: tuple[float, float, float, float],
    ) -> tuple[np.ndarray, Affine, CRS]:
        """指定 bbox の DEM を読み込む。

        Args:
            bbox: (west, south, east, north) の WGS84 座標。

        Returns:
            (dem, transform, crs)
            - dem: 標高配列 (2D float32). NoData は 9999.0。
            - transform: アフィン変換。
            - crs: 座標参照系。

        Raises:
            FileNotFoundError: DEM データが見つからない場合。
        """
        ...
