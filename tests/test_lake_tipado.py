"""Testes do Parquet tipado do lake de remuneração (contrato de colunas)."""

from __future__ import annotations

import json
import unicodedata
from datetime import date
from decimal import Decimal
from importlib import resources
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from quantilica.analytics.lake import check_dataset
from quantilica.analytics.lake_nomes import (
    PREFIXOS_CRIPTICOS,
    nome_conforma,
    tipo_logico_de_arrow,
    tipos_logicos_esperados,
)
from quantilica.analytics.schema import DataContract

from transparencia_sp_fetcher import lake as lake_mod
from transparencia_sp_fetcher.lake import (
    CONTRACT_SUFFIX,
    CONTRACTS_DIR,
    CONTRACTS_PACKAGE,
    DATASETS,
    SOURCE_ID,
    contrato,
    converter,
)

DEC2 = "decimal128(18, 2)"
DATE = "date32[day]"

CABECALHO = (
    "NOME;CPF;CARGO;ORGÃO;REMUNERAÇÃO DO MÊS;FÉRIAS E 13º SALÁRIO;"
    "PAGAMENTOS EVENTUAIS;LICENÇA PRÊMIO INDENIZADA;"
    "ABONO PERMANÊNCIA & OUTRAS INDENIZAÇÕES;REDUTOR SALARIAL;TOTAL LIQUÍDO (R$);"
    "GRUPO;SITUAÇÃO DE DESLIGAMENTO;REGIME DE CONTRATAÇÃO;JORNADA;REFERÊNCIA;GRAU;"
    "INGRESSO;NOMEAÇÃO"
)
LINHAS = (
    "ANA TESTE;***.337.308-**;ANALISTA;SECRETARIA X;1.400,50;100,00;200,00;300,00;"
    "400,00;-50,00;1.200,25;ATIVOS;EM EXERCICIO;TITULAR;08;0000000001;C;"
    "16/06/2025;17/06/2025",
    "BIA TESTE;***.000.001-**;MEDICA;SECRETARIA Y;12.345,67;0,00;0,00;0,00;0,00;"
    ",64;999.999,99;APOSENTADO;APOSENTADORIA;;00;;;01/01/1900;",
)
TIPOS_ESPERADOS = {
    "nome_servidor": "string",
    "cpf": "string",
    "nome_cargo": "string",
    "nome_orgao": "string",
    "grupo_funcional": "string",
    "situacao_funcional": "string",
    "regime_contratacao": "string",
    "jornada_trabalho": "string",
    "referencia_salarial": "string",
    "grau": "string",
    "data_ingresso": DATE,
    "data_nomeacao_cargo": DATE,
    "valor_remuneracao_mes": DEC2,
    "valor_remuneracao_mes_com_abono_e_redutor": DEC2,
    "valor_ferias_13o_salario": DEC2,
    "valor_pagamentos_eventuais": DEC2,
    "valor_licenca_premio_indenizada": DEC2,
    "valor_abono_permanencia_outras_indenizacoes": DEC2,
    "valor_redutor_salarial": DEC2,
    "valor_total_bruto": DEC2,
    "valor_total_liquido": DEC2,
}


def _convert(tmp_path: Path, csv: str | None = None):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "remuneracao").mkdir(parents=True)
    texto = csv if csv is not None else "\n".join((CABECALHO, *LINHAS)) + "\n"
    (raw / "remuneracao" / "remuneracao_corrente@20261126.csv").write_text(
        texto, encoding="utf-8"
    )
    return converter.convert(raw, lake), lake


def _parquets(lake: Path) -> list[Path]:
    return sorted((lake / SOURCE_ID / "remuneracao").rglob("*.parquet"))


def test_contrato_valido_e_empacotado() -> None:
    texto = (
        resources.files(CONTRACTS_PACKAGE) / CONTRACTS_DIR / "remuneracao.columns.toml"
    ).read_text(encoding="utf-8")
    parsed = DataContract.from_toml(texto)
    assert parsed.check_definition() is None
    assert parsed.dataset_id == "remuneracao"
    assert contrato("remuneracao").sha256() == parsed.sha256()
    with pytest.raises(FileNotFoundError):
        contrato("nao-existe")


def test_nao_ha_contrato_orfao_nem_dataset_sem_contrato() -> None:
    pasta = resources.files(CONTRACTS_PACKAGE) / CONTRACTS_DIR
    ids = {
        p.name.removesuffix(CONTRACT_SUFFIX)
        for p in pasta.iterdir()
        if p.name.endswith(CONTRACT_SUFFIX)
    }
    assert ids == set(DATASETS)
    assert set(converter.datasets()) == ids


def test_toda_coluna_tem_descricao_nome_conforme_e_so_os_9_valores_tem_unidade() -> (
    None
):
    campos = contrato("remuneracao").fields
    assert [f.name for f in campos] == list(TIPOS_ESPERADOS)
    for f in campos:
        assert f.description and f.description.endswith("."), f.name
        assert nome_conforma(f.name), f.name
        assert not f.name.startswith(tuple(PREFIXOS_CRIPTICOS)), f.name
        assert f.nome_na_fonte, f.name
        assert (f.unidade == "R$") == f.name.startswith("valor_"), f.name
    assert sum(f.name.startswith("valor_") for f in campos) == 9


def test_eras_distintas_sao_uma_coluna_so_com_todos_os_cabecalhos() -> None:
    por_nome = {f.name: f for f in contrato("remuneracao").fields}
    assert set(por_nome["valor_total_liquido"].nome_na_fonte) >= {
        "TOTLIQ",
        "TOTLIQ_FINAL",
        "TOTAL LIQUÍDO (R$)",
        "RENDIMENTO LÍQUIDO",
    }
    assert set(por_nome["grupo_funcional"].nome_na_fonte) == {"GRUPO", "SITUAÇÃO"}
    # o total da série antiga NÃO é a remuneração do mês: colunas separadas
    assert not set(por_nome["valor_remuneracao_mes"].nome_na_fonte) & set(
        por_nome["valor_remuneracao_mes_com_abono_e_redutor"].nome_na_fonte
    )


def test_nomes_e_tipos_do_parquet_sao_os_do_contrato(tmp_path: Path) -> None:
    result, lake = _convert(tmp_path)

    assert (result.converted, result.skipped, result.errors) == (1, 0, [])
    [parquet] = _parquets(lake)
    schema = pq.read_schema(parquet)
    esperado_presente = {
        k: v
        for k, v in TIPOS_ESPERADOS.items()
        if k not in ("valor_remuneracao_mes_com_abono_e_redutor", "valor_total_bruto")
    }
    assert {f.name: str(f.type) for f in schema} == esperado_presente
    assert schema.names == list(esperado_presente)  # ordem do contrato
    for f in schema:
        assert not pa.types.is_large_string(f.type), f.name
        assert not pa.types.is_null(f.type), f.name
        esperado = tipos_logicos_esperados(f.name)
        if esperado is not None:
            assert tipo_logico_de_arrow(str(f.type)) in esperado, f.name
    assert check_dataset(lake / SOURCE_ID / "remuneracao") == []


def test_valores_lidos(tmp_path: Path) -> None:
    _, lake = _convert(tmp_path)

    [parquet] = _parquets(lake)
    primeira, segunda = pq.read_table(parquet).to_pylist()
    assert primeira["valor_remuneracao_mes"] == Decimal("1400.50")  # 1.400,50
    assert primeira["valor_redutor_salarial"] == Decimal("-50.00")
    assert primeira["valor_total_liquido"] == Decimal("1200.25")
    assert primeira["data_ingresso"] == date(2025, 6, 16)
    assert primeira["data_nomeacao_cargo"] == date(2025, 6, 17)
    assert primeira["cpf"] == "***.337.308-**"  # exatamente como a fonte publica
    assert primeira["jornada_trabalho"] == "08"  # zeros à esquerda
    assert primeira["referencia_salarial"] == "0000000001"
    assert "valor_remuneracao_mes_com_abono_e_redutor" not in primeira
    assert "valor_total_bruto" not in primeira
    assert segunda["valor_remuneracao_mes"] == Decimal("12345.67")
    assert segunda["valor_redutor_salarial"] == Decimal("0.64")  # ",64"
    assert segunda["valor_total_liquido"] == Decimal("999999.99")
    assert segunda["data_ingresso"] == date(1900, 1, 1)
    assert segunda["data_nomeacao_cargo"] is None
    assert segunda["regime_contratacao"] is None
    assert segunda["jornada_trabalho"] == "00"


def test_cpf_mascarado_nao_e_desmascarado_nem_removido(tmp_path: Path) -> None:
    _, lake = _convert(tmp_path)

    [parquet] = _parquets(lake)
    cpfs = pq.read_table(parquet).column("cpf").to_pylist()
    assert cpfs == ["***.337.308-**", "***.000.001-**"]


def test_rodape_registra_esquema_contrato_e_conversor(tmp_path: Path) -> None:
    _, lake = _convert(tmp_path)

    [parquet] = _parquets(lake)
    meta = {
        k.decode(): v.decode()
        for k, v in (pq.read_schema(parquet).metadata or {}).items()
    }
    assert meta["quantilica.schema_version"] == "2"
    assert meta["quantilica.contract.version"] == "2"
    assert meta["quantilica.contract.id"] == "remuneracao"
    assert meta["quantilica.contract.sha256"] == contrato("remuneracao").sha256()
    assert meta["quantilica.source_id"] == SOURCE_ID
    assert "transparencia-sp-fetcher" in meta["quantilica.converter"]
    assert not json.loads(meta.get("quantilica.cast_nulls", "{}"))
    descritor = json.loads(
        (lake / SOURCE_ID / "remuneracao" / "_dataset.json").read_text()
    )
    assert descritor["schema_version"] == 2
    assert descritor["contract_version"] == 2
    assert descritor["partition_keys"] == ["ano", "mes"]


def test_cabecalho_em_outra_caixa_e_sem_acento_ainda_casa(tmp_path: Path) -> None:
    sem_acento = (
        unicodedata.normalize("NFKD", CABECALHO).encode("ascii", "ignore").decode()
    ).lower()
    assert sem_acento != CABECALHO.lower()

    result, lake = _convert(tmp_path, csv="\n".join((sem_acento, *LINHAS)) + "\n")

    assert result.errors == [], result.errors
    [parquet] = _parquets(lake)
    esperado_presente = [
        k
        for k in TIPOS_ESPERADOS
        if k not in ("valor_remuneracao_mes_com_abono_e_redutor", "valor_total_bruto")
    ]
    assert pq.read_schema(parquet).names == esperado_presente


def test_data_impossivel_acima_da_tolerancia_falha_com_a_coluna(
    tmp_path: Path,
) -> None:
    ruim = LINHAS[0].replace("16/06/2025", "31/02/2025")

    result, lake = _convert(
        tmp_path, csv="\n".join((CABECALHO, ruim, LINHAS[1])) + "\n"
    )

    assert result.converted == 0
    [erro] = result.errors
    assert "data_ingresso" in erro and "31/02/2025" in erro
    assert not _parquets(lake)


def test_milhar_sem_virgula_e_ambiguo_so_se_o_contrato_nao_declara_separador() -> None:
    """Toda coluna numérica declara ``separador_decimal`` (``1.234`` = milhar)."""
    for f in contrato("remuneracao").fields:
        if f.tipo.startswith("decimal"):
            assert f.separador_decimal == ",", f.name


def test_segunda_rodada_pula_e_contrato_editado_reconverte(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "remuneracao").mkdir(parents=True)
    (raw / "remuneracao" / "remuneracao_corrente@20261126.csv").write_text(
        "\n".join((CABECALHO, *LINHAS)) + "\n", encoding="utf-8"
    )
    assert converter.convert(raw, lake).converted == 1
    again = converter.convert(raw, lake)
    assert (again.converted, again.skipped) == (0, 1)

    editado = DataContract.from_toml(
        contrato("remuneracao")
        .to_toml()
        .replace("contract_version = 2", "contract_version = 3")
    )
    monkeypatch.setattr(lake_mod, "contrato", lambda _id: editado)
    refeito = converter.convert(raw, lake)
    assert (refeito.converted, refeito.skipped, refeito.errors) == (1, 0, [])
