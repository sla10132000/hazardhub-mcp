"""bootstrap.py のテスト — id CountryContext が Registry に登録されること。"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from hazardhub_mcp.bootstrap import setup
from core.backend.registry import get_context
from core.backend.types.errors import UnsupportedCountryError
import pytest


def test_setup_registers_id_context():
    setup()
    ctx = get_context("id")
    assert ctx.country == "id"
    assert ctx.hazard is not None
    assert ctx.geocoder is not None
    assert ctx.dem is not None


def test_other_country_raises():
    setup()
    with pytest.raises(UnsupportedCountryError):
        get_context("jp")
