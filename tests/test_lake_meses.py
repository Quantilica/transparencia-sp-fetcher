"""Cada mês entra uma vez só no lake, e só com o conteúdo dele."""

from __future__ import annotations

import zipfile
from datetime import datetime
from pathlib import Path

import polars as pl
import pytest

import transparencia_sp_fetcher.lake as lake_mod
from transparencia_sp_fetcher.lake import converter

from .rar_fixture import make_rar4

CAB = "Nome;Cargo;Orgao;Remuneracao do Mes;Total Liquido (R$)\n"
ATIVOS = "FULANO;ANALISTA;FAZENDA;1.400,50;1.200,00\n"
APOSENTADOS = "BELTRANO;AUDITOR;FAZENDA;3.250,00;2.800,00\n"
PENSIONISTAS = "SICRANO;;FAZENDA;2.250,00;1.800,00\n"
TODOS = ATIVOS + APOSENTADOS + PENSIONISTAS


def _zip(
    path: Path, membros: dict[str, str], data: tuple[int, int, int] = (2026, 7, 1)
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        for nome, linhas in membros.items():
            info = zipfile.ZipInfo(nome, (*data, 0, 0, 0))
            zf.writestr(info, (CAB + linhas).encode("utf-8-sig"))
    return path


def _historico(raw: Path, mes: str, carimbo: str = "20260817", **kw) -> Path:
    return _zip(
        raw / "remuneracao-historico" / f"remuneracao-historico_{mes}@{carimbo}.zip",
        kw.pop("membros", {"Remuneracao.csv": TODOS}),
        **kw,
    )


def _rar(raw: Path, mes: str, linhas: str = TODOS) -> Path:
    path = raw / "remuneracao-rar" / f"remuneracao-rar_{mes}@20240903.rar"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(make_rar4([("Remuneracao.txt", (CAB + linhas).encode("latin-1"))]))
    return path


def _saidas(lake: Path) -> dict[str, int]:
    return {
        p.name: pl.read_parquet(p).height
        for p in (lake / "transparencia-sp" / "remuneracao").rglob("*.parquet")
    }


def _plano(raw: Path) -> dict[str, str | None]:
    return {p.path.name: p.skip_reason for p in converter.inventory(raw)}


@pytest.fixture
def pastas(tmp_path: Path) -> tuple[Path, Path]:
    raw = tmp_path / "raw"
    raw.mkdir()
    return raw, tmp_path / "lake"


@pytest.fixture
def com_rar() -> None:
    try:
        lake_mod._libarchive()
    except lake_mod.RarUnavailableError:
        pytest.skip("sem libarchive")


GRUPOS = {
    "RemuneracaoAtivos.csv": ATIVOS,
    "RemuneracaoAposentados.csv": APOSENTADOS,
    "RemuneracaoPensionistas.csv": PENSIONISTAS,
}


def test_rar_do_mes_que_tem_historico_sai_do_lake(pastas, com_rar) -> None:
    raw, lake = pastas
    _rar(raw, "2023-04")
    _rar(raw, "2023-03")
    assert converter.convert(raw, lake).converted == 2

    _historico(raw, "2023-04")
    res = converter.convert(raw, lake)

    assert (res.converted, res.errors) == (1, [])
    assert set(_saidas(lake)) == {
        "remuneracao-rar_2023-03__remuneracao.parquet",
        "remuneracao-historico_2023-04__remuneracao.parquet",
    }
    assert any("vem do ZIP do histórico" in w for w in res.warnings)
    assert _plano(raw) == {
        "remuneracao-historico_2023-04@20260817.zip": None,
        "remuneracao-rar_2023-03@20240903.rar": None,
        "remuneracao-rar_2023-04@20240903.rar": "gemeo",
    }
    de_novo = converter.convert(raw, lake)
    assert (de_novo.converted, de_novo.warnings) == (0, [])


def test_rar_fica_se_o_historico_do_mes_falha(pastas, com_rar) -> None:
    raw, lake = pastas
    _rar(raw, "2023-04")
    ruim = _historico(raw, "2023-04")
    ruim.write_bytes(b"PK\x03\x04 truncado")

    res = converter.convert(raw, lake)

    assert len(res.errors) == 1
    assert set(_saidas(lake)) == {"remuneracao-rar_2023-04__remuneracao.parquet"}


def test_grupos_repetidos_pelo_consolidado_nao_entram(pastas) -> None:
    raw, lake = pastas
    _historico(raw, "2026-05", membros={"Remuneracao.csv": TODOS, **GRUPOS})

    res = converter.convert(raw, lake)

    assert (res.converted, res.errors, res.warnings) == (1, [], [])
    assert _saidas(lake) == {"remuneracao-historico_2026-05__remuneracao.parquet": 3}


def test_saidas_antigas_dos_grupos_sao_apagadas(
    pastas, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, lake = pastas
    _historico(raw, "2026-05", membros={"Remuneracao.csv": TODOS, **GRUPOS})
    with monkeypatch.context() as m:  # como gravava a revisão anterior
        m.setattr(lake_mod, "REVISAO_DO_CONVERSOR", {"remuneracao": 2})
        m.setattr(lake_mod, "_sem_grupos_repetidos", lambda _p, _k, n: (n, None))
        converter.convert(raw, lake)
    assert len(_saidas(lake)) == 4

    res = converter.convert(raw, lake)

    assert (res.converted, res.errors, len(res.warnings)) == (1, [], 3)
    assert _saidas(lake) == {"remuneracao-historico_2026-05__remuneracao.parquet": 3}
    assert converter.convert(raw, lake).converted == 0


@pytest.mark.parametrize(
    "membros",
    [
        {"Remuneracao.csv": ATIVOS, **GRUPOS},  # a soma não bate
        GRUPOS,  # não há consolidado
    ],
)
def test_grupos_ficam_quando_o_consolidado_nao_os_cobre(pastas, membros) -> None:
    raw, lake = pastas
    _historico(raw, "2026-05", membros=membros)

    res = converter.convert(raw, lake)

    assert (res.converted, res.errors) == (len(membros), [])
    assert bool(res.warnings) == ("Remuneracao.csv" in membros)


def test_soma_dos_grupos_sem_linha_de_cabecalho(tmp_path: Path) -> None:
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("Remuneracao.csv", TODOS.rstrip("\n"))
        for nome, linhas in GRUPOS.items():
            zf.writestr(nome, CAB + linhas)
    nomes: list[str | None] = ["Remuneracao.csv", *GRUPOS]

    assert lake_mod._sem_grupos_repetidos(path, "zip", nomes) == (
        ["Remuneracao.csv"],
        None,
    )


def test_conteudo_de_outro_mes_da_lugar_a_versao_anterior(pastas) -> None:
    raw, lake = pastas
    _historico(raw, "2018-03", "20180510", data=(2018, 4, 16))
    assert converter.convert(raw, lake).converted == 1
    # republicação com o arquivo de um ano antes
    _historico(
        raw,
        "2018-03",
        "20240903",
        data=(2017, 4, 13),
        membros={"Remuneracao.csv": ATIVOS},
    )

    res = converter.convert(raw, lake)

    assert (res.converted, res.skipped, res.errors) == (0, 1, [])
    assert ["2017-04-13" in w for w in res.warnings] == [True]
    assert _saidas(lake) == {"remuneracao-historico_2018-03__remuneracao.parquet": 3}
    assert _plano(raw) == {
        "remuneracao-historico_2018-03@20180510.zip": None,
        "remuneracao-historico_2018-03@20240903.zip": "gemeo",
    }


def test_conteudo_de_outro_mes_sem_versao_boa_nao_entra(
    pastas, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, lake = pastas
    _historico(raw, "2018-03", data=(2017, 4, 13))
    with monkeypatch.context() as m:  # como gravava a revisão anterior
        m.setattr(lake_mod, "REVISAO_DO_CONVERSOR", {"remuneracao": 2})
        m.setattr(lake_mod, "_conferir_mes", lambda *_: None)
        converter.convert(raw, lake)
    assert len(_saidas(lake)) == 1

    res = converter.convert(raw, lake)

    assert (res.converted, res.errors) == (0, [])
    assert _saidas(lake) == {}
    # a auditoria continua a acusar o mês que falta
    assert _plano(raw) == {"remuneracao-historico_2018-03@20260817.zip": None}


def test_data_do_conteudo_pelo_rar(tmp_path: Path, com_rar, monkeypatch) -> None:
    rar = _rar(tmp_path, "2018-03")
    assert lake_mod._data_do_conteudo(rar, "rar") is not None
    monkeypatch.setattr(lake_mod, "_rar_backend", lambda: ("7z", "7z"))
    monkeypatch.setattr(
        lake_mod,
        "_sevenzip_entries",
        lambda *_: [
            {"Path": "Remuneracao.txt", "Modified": "2017-04-13 12:21:44"},
            {"Path": "leia.pdf", "Modified": "2020-01-01 00:00:00"},
            {"Path": "sem-data.txt"},
        ],
    )
    assert lake_mod._data_do_conteudo(rar, "rar") == datetime(2017, 4, 13).date()
