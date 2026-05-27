"""MCP サーバー起動時の Registry セットアップ (id のみ)。

registry.init_all() は使わず、id プロバイダーのみを明示的に登録する。
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def setup() -> None:
    """インドネシア CountryContext を Registry に登録する。"""
    import providers.id.backend.register  # noqa: F401 — import side-effect で register() が呼ばれる
    logger.info("id CountryContext 登録完了")
