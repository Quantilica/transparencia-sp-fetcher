"""Tests for transparencia-sp-fetcher lake converter."""

from __future__ import annotations

import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import polars as pl
from quantilica.analytics.lake import check_dataset

from transparencia_sp_fetcher.lake import converter


def test_converter_metadata() -> None:
    """Verify converter source_id and dataset list."""
    assert converter.source_id == "transparencia-sp"
    assert "remuneracao" in converter.datasets()


def test_converter_empty_dir(tmp_path: Path) -> None:
    """Test convert with empty input directory."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    lake_dir = tmp_path / "lake"
    lake_dir.mkdir()

    res = converter.convert(raw_dir, lake_dir)
    assert res.converted == 0
    assert res.skipped == 0
    assert not res.errors


def test_convert_remuneracao_csv_and_zip(tmp_path: Path) -> None:
    """Test converting raw SP payroll CSV and ZIP archives."""
    raw_dir = tmp_path / "raw" / "remuneracao"
    raw_dir.mkdir(parents=True)
    lake_dir = tmp_path / "lake"
    lake_dir.mkdir()

    # Synthetic SP Transparency Portal CSV content
    csv_content = (
        "Nome;Cargo;Orgao;Remuneração do Mês;Redutor Salarial;Total Líquido (R$)\n"
        "FULANO DE TAL;ANALISTA;SECRETARIA DA FAZENDA;1.400,50;-200,50;1.200,00\n"
        "BELTRANO DA SILVA;AUDITOR;SECRETARIA DA FAZENDA;3.250,00;-450,00;2.800,00\n"
    )

    # 1. Standalone CSV with YYYY-MM in filename
    csv_file = raw_dir / "remuneracao_2024-05@20261101.csv"
    csv_file.write_text(csv_content, encoding="latin-1")

    # 2. ZIP file with YYYY_MM in filename
    zip_file = raw_dir / "remuneracao_2024_06@20261101.zip"
    with zipfile.ZipFile(zip_file, "w") as zf:
        zf.writestr("Remuneracao_2024_06.csv", csv_content.encode("utf-8-sig"))

    res = converter.convert(raw_dir.parent, lake_dir)
    assert res.converted == 2
    assert not res.errors

    ds_dir = lake_dir / "transparencia-sp" / "remuneracao"
    errors = check_dataset(ds_dir)
    assert not errors, f"Lake dataset errors: {errors}"

    # Check partitions
    p_may = ds_dir / "ano=2024" / "mes=5"
    p_jun = ds_dir / "ano=2024" / "mes=6"
    assert p_may.is_dir()
    assert p_jun.is_dir()
    assert p_may.parent.name == "ano=2024"
    assert p_may.name == "mes=5"
    assert p_jun.parent.name == "ano=2024"
    assert p_jun.name == "mes=6"

    # Read parquet and verify numeric parsing and schema
    parquet_may = list(p_may.glob("*.parquet"))[0]
    df = pl.read_parquet(parquet_may)
    assert df.height == 2
    assert "valor_remuneracao_mes" in df.columns
    assert "valor_total_liquido" in df.columns
    assert "valor_redutor_salarial" in df.columns
    assert df["valor_remuneracao_mes"][0] == Decimal("1400.50")
    assert df["valor_total_liquido"][0] == Decimal("1200.00")
    assert df["valor_redutor_salarial"][0] == Decimal("-200.50")


def test_dicionario_nao_e_serie_mensal(tmp_path: Path) -> None:
    """dicionario_remuneracao@...xlsx e arquivo auxiliar: nao e erro nem partição."""
    raw = tmp_path / "raw" / "remuneracao"
    raw.mkdir(parents=True)
    (raw / "dicionario_remuneracao@20261030.xlsx").write_bytes(b"PK\x03\x04xlsx")
    res = converter.convert(raw.parent, tmp_path / "lake")
    assert res.errors == []
    assert res.converted == 0
    ds = tmp_path / "lake" / "transparencia-sp" / "remuneracao"
    assert not ds.is_dir() or not list(ds.glob("ano=*"))


def test_linha_com_campos_a_mais_vai_para_a_ultima_coluna(tmp_path: Path) -> None:
    """RemuneracaoAtivos.txt com `;` embutido: nenhuma linha se perde nem trunca."""
    raw = tmp_path / "raw" / "remuneracao"
    raw.mkdir(parents=True)
    txt = (
        "Nome;Cargo;TOTLIQ;Orgao\n"
        "FULANO;ANALISTA;1.000,00;ok\n"
        "BELTRANO;AUDITOR;2.000,00;texto;com;separador\n"
        'CICLANO;"MEDICO; PLANTAO";3.000,00;"aspas; ok"\n'
        "DEUTRANO;FISCAL;4.000,00;ok\n"
    )
    with zipfile.ZipFile(raw / "remuneracao_2026-05@20260817.zip", "w") as zf:
        zf.writestr("RemuneracaoAtivos.txt", txt.encode("utf-8-sig"))
    res = converter.convert(raw.parent, tmp_path / "lake")
    assert res.errors == [], res.errors
    assert res.converted == 1
    ds = tmp_path / "lake" / "transparencia-sp" / "remuneracao"
    assert check_dataset(ds) == []
    df = pl.read_parquet(next((ds / "ano=2026" / "mes=5").glob("*.parquet")))
    assert df.height == 4
    assert df["nome_servidor"].to_list() == [
        "FULANO",
        "BELTRANO",
        "CICLANO",
        "DEUTRANO",
    ]
    assert df["nome_orgao"].to_list() == [
        "ok",
        "texto;com;separador",
        "aspas; ok",
        "ok",
    ]
    assert df["nome_cargo"][2] == "MEDICO; PLANTAO"
    assert df["valor_total_liquido"].to_list() == [
        Decimal(v) for v in ("1000", "2000", "3000", "4000")
    ]


_CABECALHO = (
    "NOME;CARGO;ORGÃO;REMUNERAÇÃO;FÉRIAS/13º;PAGAMENTOS EVENTUAIS;LICENÇA PRÊMIO;"
    "ABONO PERMANÊNCIA;REDUTOR;RENDIMENTO LÍQUIDO;GRUPO;SITUAÇÃO FUNCIONAL;"
    "REGIME DE CONTRATAÇÃO;JORNADA DE TRABALHO;REFERENCIA;GRAU;DATA DE INGRESSO;"
    "DATA DE NOMEAÇÃO NO CARGO"
)
_ATIVO = (
    "ANA FICTICIA DE TESTE  ;ESTAGIARIO;FUNDACAO EXEMPLO;1.400,00;0,00;0,00;"
    "0,00;0,00;0,00;1.400,00;ATIVOS;EM EXERCICIO NORMAL DE TRABALHO;BOLSISTA;00;;;;"
    "16/06/2025"
)
_PENSIONISTA = (
    "BRUNO FICTICIO DE TESTE       ;BENEFICIARIO DE SERVIDOR;PREVIDENCIA EXEMPLO;"
    "2.606,25;0,00;0,00;0,00;0,00;0,00;2.606,25;PENSIONISTA;;;00;;;07/08/2008;"
    "07/02/2009"
)


def _convert_zip(tmp_path: Path, member: str, text: str):
    raw = tmp_path / "raw" / "remuneracao"
    raw.mkdir(parents=True)
    with zipfile.ZipFile(raw / "remuneracao_2026-05@20260817.zip", "w") as zf:
        zf.writestr(member, text.encode("utf-8-sig"))
    res = converter.convert(raw.parent, tmp_path / "lake")
    ds = tmp_path / "lake" / "transparencia-sp" / "remuneracao"
    return res, ds


def test_csv_sem_cabecalho_usa_nomes_atuais_e_nao_perde_linha(tmp_path: Path) -> None:
    """Regressão 2026-05: sem cabeçalho, a 1ª linha dava nome às colunas (e ``''``)."""
    # o portal publicou cada linha em dobro; o lake espelha o que veio
    texto = "\n".join([_ATIVO, _ATIVO, _PENSIONISTA, _PENSIONISTA]) + "\n"
    res, ds = _convert_zip(tmp_path, "RemuneracaoPensionistas.csv", texto)
    assert res.errors == [], res.errors
    df = pl.read_parquet(next((ds / "ano=2026" / "mes=5").glob("*.parquet")))
    # nomes do contrato, e não os do cabeçalho de 2025-07 (cpf ausente nessa era)
    assert df.columns[:4] == [
        "nome_servidor",
        "nome_cargo",
        "nome_orgao",
        "grupo_funcional",
    ]
    assert "remuneracao" not in df.columns and "rendimento_liquido" not in df.columns
    assert all(c.strip() and "duplicated" not in c for c in df.columns)
    assert df.height == 4  # a primeira linha é registro, não cabeçalho
    assert df["nome_servidor"][0] == "ANA FICTICIA DE TESTE"  # sem o preenchimento
    assert df["valor_total_liquido"].to_list() == [
        Decimal(v) for v in ("1400.00", "1400.00", "2606.25", "2606.25")
    ]
    assert df["data_nomeacao_cargo"].to_list()[0] == date(2025, 6, 16)


def test_csv_com_cabecalho_nao_muda(tmp_path: Path) -> None:
    """Com cabeçalho (2026-04), a 1ª linha segue sendo o cabeçalho."""
    texto = "\n".join([_CABECALHO, _ATIVO, _PENSIONISTA]) + "\n"
    res, ds = _convert_zip(tmp_path, "Remuneracao.csv", texto)
    assert res.errors == [], res.errors
    df = pl.read_parquet(next((ds / "ano=2026" / "mes=5").glob("*.parquet")))
    assert df.height == 2
    assert df.columns[:4] == [
        "nome_servidor",
        "nome_cargo",
        "nome_orgao",
        "grupo_funcional",
    ]
    assert df["valor_ferias_13o_salario"].to_list() == [Decimal("0.00")] * 2
    assert df["regime_contratacao"].to_list() == ["BOLSISTA", None]


def test_csv_sem_cabecalho_de_outra_largura_da_erro(tmp_path: Path) -> None:
    """Sem cabeçalho e fora das 18 colunas atuais, os nomes não se adivinham."""
    res, _ = _convert_zip(tmp_path, "Remuneracao.csv", "FULANO;ANALISTA;1.000,00\n")
    assert res.converted == 0
    assert len(res.errors) == 1
    assert "sem cabeçalho" in res.errors[0]
