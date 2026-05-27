"""Country enum — 対応国の正規定義。"""
from __future__ import annotations

from enum import Enum


class Country(str, Enum):
    """対応国コード (ISO 3166-1 alpha-2)。"""

    JP = "jp"
    ID = "id"
