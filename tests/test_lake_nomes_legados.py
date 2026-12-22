"""Testes de transição dos nomes legados e novos em transparencia-sp."""

from __future__ import annotations

import zipfile
from pathlib import Path

from quantilica.core.identifiers import check_lake_linkage

from transparencia_sp_fetcher.lake import PARTES, converter

CSV = "NOME;CARGO;ORGAO;TOTDOMES;TOTBRUTO;TOTLIQ\nANA;ANALISTA;SP;100,00;110,00;90,00\n"


def _zip(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("remuneracao.csv", CSV.encode("utf-8-sig"))


def _toque(path: Path, data: bytes = b"x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _plano(raw: Path) -> dict[str, tuple[str | None, str | None]]:
    return {
        p.path.relative_to(raw).as_posix(): (p.dataset, p.skip_reason)
        for p in converter.inventory(raw)
    }


def test_partes_satisfaz_check_lake_linkage_strict() -> None:
    pastas_novas = [
        "remuneracao-corrente",
        "remuneracao-historico",
        "remuneracao-rar",
        "remuneracao-derivados",
        "_documentacao",
    ]
    assert (
        check_lake_linkage(
            pastas_novas, converter.datasets(), parts=PARTES, strict=True
        )
        == []
    )


def test_inventory_deduplica_legado_e_documentacao(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    _zip(raw / "historico" / "remuneracao_2023-04@20260521.zip")
    _zip(raw / "remuneracao-historico" / "remuneracao-historico_2023-04@20260521.zip")
    _toque(raw / "rar" / "remuneracao_rar_2012-06@20130805.rar")
    _toque(
        raw
        / "remuneracao-derivados"
        / "remuneracao-derivados_2012-06@20240903.parquet"
    )
    _toque(raw / "_documentacao" / "qualquer_nota.pdf")

    plano = _plano(raw)

    assert plano["historico/remuneracao_2023-04@20260521.zip"] == (None, "superado")
    assert plano[
        "remuneracao-historico/remuneracao-historico_2023-04@20260521.zip"
    ] == ("remuneracao", None)
    assert plano[
        "remuneracao-derivados/remuneracao-derivados_2012-06@20240903.parquet"
    ] == (None, "gemeo")
    assert plano["_documentacao/qualquer_nota.pdf"] == (None, "nao_tabular")


def test_convert_nao_duplica_quando_legado_e_novo_coexistem(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    lake = tmp_path / "lake"
    _zip(raw / "historico" / "remuneracao_2023-04@20260521.zip")
    _zip(raw / "remuneracao-historico" / "remuneracao-historico_2023-04@20260521.zip")

    res = converter.convert(raw, lake)

    assert res.errors == []
    assert res.converted == 1
    assert res.skipped == 1
    parquets = list((lake / "transparencia-sp" / "remuneracao").rglob("*.parquet"))
    assert len(parquets) == 1
