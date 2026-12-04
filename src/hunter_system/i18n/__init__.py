"""Textos da interface, fora dos componentes (preparação para internacionalização).

Uso: t("backup.title") ou t("status.schema", version=3).
Chave inexistente devolve a própria chave (e registra um aviso), para o erro ficar visível.
"""

from __future__ import annotations

import logging

from hunter_system.i18n.pt_BR import MESSAGES as _PT_BR

log = logging.getLogger(__name__)
_catalog: dict[str, str] = _PT_BR


def t(key: str, **kwargs: object) -> str:
    text = _catalog.get(key)
    if text is None:
        log.warning("Texto sem tradução: %s", key)
        return key
    return text.format(**kwargs) if kwargs else text
