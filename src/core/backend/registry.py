"""Adapter Registry — CountryContext の登録・参照・自動検出。"""
from __future__ import annotations

import importlib
import logging
import pkgutil

from core.backend.context import CountryContext
from core.backend.types.errors import UnsupportedCountryError

logger = logging.getLogger(__name__)

# 国コード → CountryContext のシングルトンキャッシュ
_CONTEXT_CACHE: dict[str, CountryContext] = {}


def register(ctx: CountryContext) -> None:
    """CountryContext を Registry に登録する。

    同じ国コードが既に登録されている場合は上書きする。
    """
    _CONTEXT_CACHE[ctx.country] = ctx
    logger.debug(f"CountryContext 登録: country={ctx.country!r}")


def get_context(country: str) -> CountryContext:
    """国コードに対応する CountryContext を返す。

    Args:
        country: ISO 3166-1 alpha-2 国コード (例: "jp", "id")。

    Returns:
        登録済み CountryContext。

    Raises:
        UnsupportedCountryError: 未登録の国コードが指定された場合。
    """
    ctx = _CONTEXT_CACHE.get(country)
    if ctx is None:
        raise UnsupportedCountryError(country)
    return ctx


def init_all() -> None:
    """providers/ 配下の register.py を自動検出してインポートする。

    各 providers/{country}/backend/register.py は import 時に
    register() を呼び出して CountryContext を登録する。
    """
    try:
        import providers as _providers_pkg
    except ImportError:
        logger.warning("providers パッケージが見つかりません。Adapter は登録されません。")
        return

    providers_path = getattr(_providers_pkg, "__path__", [])

    for country_info in pkgutil.iter_modules(providers_path):
        country_code = country_info.name
        module_name = f"providers.{country_code}.backend.register"
        try:
            importlib.import_module(module_name)
            logger.info(f"Adapter 登録完了: {module_name}")
        except ModuleNotFoundError:
            logger.debug(f"register.py なし (スキップ): {module_name}")
        except Exception as e:
            logger.error(f"Adapter 登録失敗: {module_name}: {e}")
