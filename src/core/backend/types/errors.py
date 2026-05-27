"""共通エラー型。"""
from __future__ import annotations


class UnsupportedCountryError(ValueError):
    """未対応の国コードが指定された場合に送出する。"""

    def __init__(self, country: str) -> None:
        super().__init__(f"未対応の国コード: {country!r}")
        self.country = country


class BboxTooLargeError(ValueError):
    """bbox が最大許容サイズを超えた場合に送出する。"""

    def __init__(self, bbox: tuple[float, float, float, float], max_deg: float) -> None:
        super().__init__(
            f"bbox が大きすぎます (最大 {max_deg}°): bbox={bbox}"
        )
        self.bbox = bbox
        self.max_deg = max_deg


class RangeTooLargeError(ValueError):
    """radius_km 等の範囲指定が最大許容値を超えた場合に送出する。"""

    def __init__(self, value: float, max_value: float, unit: str = "km") -> None:
        super().__init__(
            f"範囲が大きすぎます (最大 {max_value}{unit}): {value}{unit}"
        )
        self.value = value
        self.max_value = max_value
        self.unit = unit
