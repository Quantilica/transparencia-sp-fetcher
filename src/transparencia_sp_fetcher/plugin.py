"""Typer plugin for quantilica-cli integration."""

from __future__ import annotations

import datetime as dt
import inspect
from pathlib import Path
from typing import Any

from quantilica.cli.sdk import FetcherApp, make_resolve_groups
from quantilica.core.registry import FetcherInfo
from quantilica.core.sync import FreshnessPolicy

from .catalog import GROUP_ALIASES, GROUPS, list_datasets
from .storage import DataRepository

# O SDK espera cada alias apontando para a lista de grupos que ele expande.
ALIASES: dict[str, list[str]] = {
    alias: [canon] for alias, canon in GROUP_ALIASES.items()
}

resolve_groups = make_resolve_groups(GROUPS, ALIASES)


def path_builder(
    output_dir: Path, entry: dict[str, Any], last_modified: dt.date | None
) -> Path:
    """Build local storage path for a dataset entry."""
    return DataRepository(output_dir).path_for_entry(entry, last_modified=last_modified)


# Compatível com quantilica-cli==0.30.2 no PyPI até o release de probe_use_range.
_PROBE_KWARGS: dict[str, Any] = (
    {"probe_use_range": False}
    if "probe_use_range" in inspect.signature(FetcherApp.__init__).parameters
    else {}
)

fetcher = FetcherApp(
    name="transparencia-sp",
    help="Coletor e conversor Lake Hive de remuneração dos servidores de SP",
    info=FetcherInfo(
        id="transparencia-sp",
        nome="Portal da Transparência SP - Remuneração",
        aliases=("transparencia_sp",),
        orgao="Controladoria Geral do Estado de São Paulo (CGE-SP)",
        licenca=(
            "Sem licença declarada; dados públicos pela Lei 12.527/2011 (LAI) "
            "e Decreto 8.777/2016"
        ),
        homepage="https://www.transparencia.sp.gov.br",
        cadencia="monthly",
        dominio="fiscal",
    ),
    groups_dict=GROUPS,
    aliases_dict=ALIASES,
    list_datasets=list_datasets,
    path_builder=path_builder,
    default_output=Path("/data/transparencia-sp"),
    freshness_policy=FreshnessPolicy.HEAD_FALLBACK_GET,
    **_PROBE_KWARGS,
)


def convert(
    input_dir: Path,
    lake_dir: Path,
    *,
    dataset: list[str] | None = None,
    force: bool = False,
) -> Any:
    """Converte arquivos brutos de transparencia-sp para o lake Hive (Parquet)."""
    try:
        from transparencia_sp_fetcher import lake
    except ImportError as exc:
        raise ImportError(
            "Conversão para o lake requer o extra 'analysis'. "
            "Instale com: quantilica install transparencia-sp --extra analysis"
        ) from exc
    return lake.converter.convert(input_dir, lake_dir, datasets=dataset, force=force)


fetcher.command_convert(convert)
fetcher.command_pipeline(convert)


app = fetcher.app
