"""Dataset catalog for transparencia-sp-fetcher.

A série histórica não é endereçável por ``ano``/``mes``: cada mês tem um
``id`` numérico publicado na página de remuneração. O grupo ``historico`` é
portanto descoberto a partir da tabela real; ``corrente`` e ``dicionario`` são
estáticos.
"""

from __future__ import annotations

from typing import Any

from quantilica.core.identifiers import entry_id

from ._catalog_base import DatasetEntry, GroupInfo, static_dataset
from .client import TransparenciaSpClient
from .constants import (
    DICIONARIO_URL,
    DOWNLOAD_CORRENTE_URL,
    RAR_END,
    RAR_START,
    rar_url,
)

__all__ = [
    "DatasetEntry",
    "GroupInfo",
    "GROUPS",
    "GROUP_ALIASES",
    "list_datasets",
]

_HISTORICO_CACHE: list[dict[str, Any]] | None = None

CORRENTE_GROUP = "remuneracao-corrente"
HISTORICO_GROUP = "remuneracao-historico"
RAR_GROUP = "remuneracao-rar"
DOCUMENTACAO_GROUP = "_documentacao"

GROUPS: dict[str, dict[str, Any]] = {
    CORRENTE_GROUP: GroupInfo(
        name="Remuneração dos Servidores Públicos de SP (Mês Corrente)",
        entries=[
            static_dataset(
                CORRENTE_GROUP,
                id=CORRENTE_GROUP,
                name="Remuneração dos Servidores SP - Arquivo Consolidado Corrente",
                url=DOWNLOAD_CORRENTE_URL,
                ext="csv",
            )
        ],
    ).to_dict(),
    HISTORICO_GROUP: GroupInfo(
        name="Remuneração dos Servidores SP — Série Histórica Mensal",
        entries=[],
    ).to_dict(),
    RAR_GROUP: GroupInfo(
        name="Remuneração dos Servidores SP — Série Antiga (RAR, jun/2012–mar/2023)",
        entries=[],
    ).to_dict(),
    DOCUMENTACAO_GROUP: GroupInfo(
        name="Dicionário de Dados de Remuneração",
        entries=[
            static_dataset(
                DOCUMENTACAO_GROUP,
                id="dicionario_remuneracao",
                name="Dicionário de Dados - Remuneração SP",
                url=DICIONARIO_URL,
                ext="xlsx",
            )
        ],
    ).to_dict(),
}

GROUP_ALIASES: dict[str, str] = {
    "corrente": CORRENTE_GROUP,
    "historico": HISTORICO_GROUP,
    "rar": RAR_GROUP,
    "dicionario": DOCUMENTACAO_GROUP,
    "padrao": CORRENTE_GROUP,
    "remuneracao": CORRENTE_GROUP,
    "sp_remuneracao": CORRENTE_GROUP,
    "servidores": CORRENTE_GROUP,
    "folha": CORRENTE_GROUP,
    "serie": HISTORICO_GROUP,
    "historico_mensal": HISTORICO_GROUP,
    "serie_antiga": RAR_GROUP,
    "historico_rar": RAR_GROUP,
}


def _rar_entries() -> list[dict[str, Any]]:
    """Série antiga (RAR): 130 meses por aritmética; o servidor não a lista.

    Não há listagem nem HEAD (405, Range ignorado): a existência de cada mês foi
    conferida na varredura de 27/10/2026 e o ``check`` do SDK sonda por GET de
    cabeçalhos.
    """
    entries: list[dict[str, Any]] = []
    ano, mes = RAR_START
    while (ano, mes) <= RAR_END:
        token = f"{ano}-{mes:02d}"
        entries.append(
            DatasetEntry(
                id=entry_id(RAR_GROUP, token),
                base_id=RAR_GROUP,
                name=f"Remuneração dos Servidores SP — série antiga ({token})",
                url=rar_url(ano, mes),
                ext="rar",
                group=RAR_GROUP,
                year=ano,
                month=mes,
            ).to_dict()
        )
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return entries


def _historico_entries() -> list[dict[str, Any]]:
    """Descobre a série histórica real (cache por processo).

    Uma falha da descoberta levanta ``DiscoveryError``: nunca vira catálogo vazio.
    """
    global _HISTORICO_CACHE
    if _HISTORICO_CACHE is None:
        client = TransparenciaSpClient()
        try:
            itens = client.list_historico()
        finally:
            client.close()
        _HISTORICO_CACHE = [
            DatasetEntry(
                id=entry_id(HISTORICO_GROUP, item["label"]),
                base_id=HISTORICO_GROUP,
                name=f"Remuneração dos Servidores SP ({item['label']})",
                url=item["url"],
                ext="zip",
                group=HISTORICO_GROUP,
                year=item["ano"],
                month=item["mes"],
            ).to_dict()
            for item in itens
        ]
    return _HISTORICO_CACHE


def list_datasets(group: str | None = None) -> list[dict[str, Any]]:
    """Lista datasets for a group or all groups."""
    if group is None:
        entries: list[dict[str, Any]] = []
        entries.extend(GROUPS[CORRENTE_GROUP]["entries"])
        entries.extend(_rar_entries())
        entries.extend(_historico_entries())
        entries.extend(GROUPS[DOCUMENTACAO_GROUP]["entries"])
        return entries

    canon = GROUP_ALIASES.get(group, group)
    if canon not in GROUPS:
        raise ValueError(f"Grupo desconhecido: {group!r}")
    if canon == RAR_GROUP:
        return _rar_entries()
    if canon == HISTORICO_GROUP:
        return list(_historico_entries())
    return list(GROUPS[canon]["entries"])
