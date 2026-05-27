"""ハザード共通型。"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class RiskLevel(str, Enum):
    """リスクレベル。"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    UNKNOWN = "unknown"


@dataclass
class HazardResult:
    """ハザード評価結果 (汎用)。

    Attributes:
        risk_type:  ハザード種別 ("flood" | "landslide" | "tsunami" | "ground")
        level:      リスクレベル
        source:     データソース名
        available:  データが取得できたか
        details:    追加の詳細情報 (任意)
    """

    risk_type: str
    level: RiskLevel
    source: str
    available: bool
    details: dict | None = None
