"""Eras de cabeçalho no contrato, texto sem espaços, membro repetido, revisão."""

from __future__ import annotations

import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq
import pytest
from quantilica.analytics.lake import check_dataset

from transparencia_sp_fetcher import lake as lake_mod
from transparencia_sp_fetcher.lake import (
    REVISAO_DO_CONVERSOR,
    SOURCE_ID,
    contrato,
    converter,
)

META_REVISAO = b"quantilica.converter_revision"

# Uma linha de dado por era, com nomes fictícios. O preenchimento à direita do
# nome (`FULANO  `) é o que o portal publica a partir de 2025-07.
CABECALHOS = {
    "2012-totais": "NOME;CARGO;ORGAO;TOTDOMES;TOTBRUTO;TOTLIQ",
    "2012-totais-final": "NOME;CARGO;ORGAO;TOTMES_FINAL;TOTBRU_FINAL;TOTLIQ_FINAL",
    "2016-parcelas": (
        "NOME;CARGO;ORGAO;TOT_REMUN;TOT_FERIA13;TOT_PGEVEN;TOT_LIC_PRE;"
        "TOT_AB_PERM;TOT_REDUTOR;TOTLIQ_FINAL"
    ),
    "canonica": (
        "NOME;CARGO;ORGAO;REMUNERAÇÃO DO MÊS;FÉRIAS E 13º SALÁRIO;"
        "PAGAMENTOS EVENTUAIS;LICENÇA PRÊMIO INDENIZADA;"
        "ABONO PERMANÊNCIA & OUTRAS INDENIZAÇÕES;REDUTOR SALARIAL;"
        "TOTAL LÍQUIDO (R$);GRUPO"
    ),
    "2019-situacao": (
        "NOME;CARGO;ORGAO;SITUAÇÃO;REMUNERAÇÃO DO MÊS;FÉRIAS E 13º SALÁRIO;"
        "PAGAMENTOS EVENTUAIS;LICENÇA PRÊMIO INDENIZADA;"
        "ABONO PERMANÊNCIA & OUTRAS INDENIZAÇÕES;REDUTOR SALARIAL;"
        "TOTAL LÍQUIDO (R$)"
    ),
    "2025-cabecalho-novo": (
        "NOME;CARGO;ORGÃO;REMUNERAÇÃO;FÉRIAS/13º;PAGAMENTOS EVENTUAIS;"
        "LICENÇA PRÊMIO;ABONO PERMANÊNCIA;REDUTOR;RENDIMENTO LÍQUIDO;GRUPO;"
        "SITUAÇÃO FUNCIONAL;REGIME DE CONTRATAÇÃO;JORNADA DE TRABALHO;"
        "REFERENCIA;GRAU;DATA DE INGRESSO;DATA DE NOMEAÇÃO NO CARGO"
    ),
    "corrente": (
        "NOME;CPF;CARGO;ORGÃO;REMUNERAÇÃO DO MÊS;FÉRIAS E 13º SALÁRIO;"
        "PAGAMENTOS EVENTUAIS;LICENÇA PRÊMIO INDENIZADA;"
        "ABONO PERMANÊNCIA & OUTRAS INDENIZAÇÕES;REDUTOR SALARIAL;"
        "TOTAL LÍQUIDO (R$);GRUPO;SITUAÇÃO DE DESLIGAMENTO;"
        "REGIME DE CONTRATAÇÃO;JORNADA;REFERENCIA;GRAU;INGRESSO;NOMEAÇÃO"
    ),
}
LINHAS = {
    "2012-totais": "ANA TESTE;ANALISTA;SECRETARIA X;1400,50;1600,00;1200,25",
    "2012-totais-final": "ANA TESTE;ANALISTA;SECRETARIA X;1400,50;1600,00;1200,25",
    "2016-parcelas": (
        "ANA TESTE;ANALISTA;SECRETARIA X;1400,50;100,00;200,00;300,00;400,00;"
        "-50,00;1200,25"
    ),
    "canonica": (
        "ANA TESTE;ANALISTA;SECRETARIA X;1.400,50;100,00;200,00;300,00;400,00;"
        "-50,00;1.200,25;ATIVOS"
    ),
    "2019-situacao": (
        "ANA TESTE;ANALISTA;SECRETARIA X;ATIVOS;1.400,50;100,00;200,00;300,00;"
        "400,00;-50,00;1.200,25"
    ),
    "2025-cabecalho-novo": (
        "ANA TESTE  ;ANALISTA;SECRETARIA X;1.400,50;100,00;200,00;300,00;400,00;"
        "-50,00;1.200,25;ATIVOS;EM EXERCICIO;TITULAR;40;;C;16/06/2025;17/06/2025"
    ),
    "corrente": (
        "ANA TESTE  ;***.123.456-**;ANALISTA;SECRETARIA X;1.400,50;100,00;200,00;"
        "300,00;400,00;-50,00;1.200,25;ATIVOS;EM EXERCICIO;TITULAR;40;;C;"
        "16/06/2025;17/06/2025"
    ),
}
# (ano, mes) de cada era no bruto: o que importa ao teste é só serem distintos
PERIODOS = {era: (2012 + i, 6) for i, era in enumerate(CABECALHOS)}


def _csv(era: str) -> bytes:
    return f"{CABECALHOS[era]}\n{LINHAS[era]}\n".encode()


def _bruto_de_todas_as_eras(raw: Path) -> None:
    pasta = raw / "remuneracao"
    pasta.mkdir(parents=True, exist_ok=True)
    for era, (ano, mes) in PERIODOS.items():
        (pasta / f"remuneracao_{ano}-{mes:02d}@20261101.csv").write_bytes(_csv(era))


def _lido(lake: Path, era: str) -> pl.DataFrame:
    ano, mes = PERIODOS[era]
    pasta = lake / SOURCE_ID / "remuneracao" / f"ano={ano}" / f"mes={mes}"
    return pl.read_parquet(next(pasta.glob("*.parquet")))


COLUNAS = [f.name for f in contrato("remuneracao").fields]
D = Decimal

TIPOS = {
    **{c: pl.String for c in COLUNAS},
    "data_ingresso": pl.Date,
    "data_nomeacao_cargo": pl.Date,
    **{c: pl.Decimal(18, 2) for c in COLUNAS if c.startswith("valor_")},
}


def test_contrato_tem_as_21_colunas_do_lake_e_nenhuma_por_era() -> None:
    assert len(COLUNAS) == 21
    # um conceito, uma coluna: nada de sufixo de era nem de ano
    assert not [c for c in COLUNAS if any(ch.isdigit() for ch in c.replace("13o", ""))]


def test_toda_era_sai_com_as_mesmas_colunas_tipos_e_nomes(tmp_path: Path) -> None:
    """Achado: as colunas mudavam de nome por era (32 colunas no dataset)."""
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _bruto_de_todas_as_eras(raw)
    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    assert res.converted == len(CABECALHOS)
    assert not check_dataset(lake / SOURCE_ID / "remuneracao")

    from quantilica.analytics.lake_tipos import match_columns

    for era in CABECALHOS:
        df = _lido(lake, era)
        # `ano` e `mes` são a partição; colunas ausentes na era são omitidas
        m = match_columns(contrato("remuneracao"), CABECALHOS[era].split(";"))
        esperadas = [f.name for src, f in m.pairs if src is not None]
        assert df.columns == esperadas, era
        assert dict(df.schema) == {c: TIPOS[c] for c in esperadas}, era
        antiga = era in ("2012-totais", "2012-totais-final")
        if antiga:
            assert "valor_remuneracao_mes" not in df.columns, era
            assert df["valor_remuneracao_mes_com_abono_e_redutor"].to_list() == [
                D("1400.50")
            ], era
        else:
            assert df["valor_remuneracao_mes"].to_list() == [D("1400.50")], era
            assert "valor_remuneracao_mes_com_abono_e_redutor" not in df.columns, era
        assert df["nome_servidor"].to_list() == ["ANA TESTE"], era

    # o mesmo conteúdo, em cada era, no mesmo nome de coluna
    assert _lido(lake, "2012-totais")["valor_total_bruto"].to_list() == [D("1600.00")]
    assert _lido(lake, "2012-totais-final")["valor_total_liquido"].to_list() == [
        D("1200.25")
    ]
    parcelas = _lido(lake, "2016-parcelas")
    assert parcelas["valor_ferias_13o_salario"].to_list() == [D("100.00")]
    assert parcelas["valor_pagamentos_eventuais"].to_list() == [D("200.00")]
    assert parcelas["valor_licenca_premio_indenizada"].to_list() == [D("300.00")]
    assert parcelas["valor_abono_permanencia_outras_indenizacoes"].to_list() == [
        D("400.00")
    ]
    assert parcelas["valor_redutor_salarial"].to_list() == [D("-50.00")]
    assert parcelas["valor_total_liquido"].to_list() == [D("1200.25")]
    assert "valor_total_bruto" not in parcelas.columns  # a era não publica
    # `SITUAÇÃO` de 2019 a 2021 tem os valores de `GRUPO`
    situacao = _lido(lake, "2019-situacao")
    assert situacao["grupo_funcional"].to_list() == ["ATIVOS"]
    assert "situacao_funcional" not in situacao.columns
    novo = _lido(lake, "2025-cabecalho-novo")
    assert novo["valor_total_liquido"].to_list() == [D("1200.25")]
    assert novo["situacao_funcional"].to_list() == ["EM EXERCICIO"]
    assert "cpf" not in novo.columns
    assert novo["data_ingresso"].to_list() == [date(2025, 6, 16)]
    corrente = _lido(lake, "corrente")
    assert corrente["cpf"].to_list() == ["***.123.456-**"]  # mascarado, como veio
    assert corrente["situacao_funcional"].to_list() == ["EM EXERCICIO"]
    assert corrente["jornada_trabalho"].to_list() == ["40"]
    assert corrente["data_ingresso"].to_list() == [date(2025, 6, 16)]
    assert corrente["data_nomeacao_cargo"].to_list() == [date(2025, 6, 17)]


def test_o_dataset_une_as_eras_sem_colunas_a_mais(tmp_path: Path) -> None:
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _bruto_de_todas_as_eras(raw)
    assert converter.convert(raw, lake).errors == []
    arquivos = sorted((lake / SOURCE_ID / "remuneracao").rglob("*.parquet"))
    todos = pl.concat([pl.read_parquet(p) for p in arquivos], how="diagonal")
    assert set(todos.columns) == set(COLUNAS)
    assert todos.height == len(CABECALHOS)


def test_todo_cabecalho_de_toda_era_casa_com_uma_coluna_do_contrato() -> None:
    from quantilica.analytics.lake_tipos import match_columns

    for era, cabecalho in CABECALHOS.items():
        m = match_columns(contrato("remuneracao"), cabecalho.split(";"))
        assert not m.extras, (era, m.extras)
        assert not m.reserved, era
    # o cabeçalho de 2026-05 sem linha de cabeçalho (os nomes atuais) também
    m = match_columns(contrato("remuneracao"), list(lake_mod.CABECALHO_ATUAL))
    assert not m.extras and not m.reserved


def test_coluna_desconhecida_falha_com_o_nome_dela(tmp_path: Path) -> None:
    """``colunas_extras = "erro"``: coluna nova da fonte não passa em silêncio."""
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "remuneracao").mkdir(parents=True)
    (raw / "remuneracao" / "remuneracao_2024-05@20261101.csv").write_text(
        "Nome;Rubrica Nova;TOTAL LIQUÍDO (R$)\nANA TESTE;texto;1.234,50\n",
        encoding="utf-8",
    )
    res = converter.convert(raw, lake)
    assert res.converted == 0
    assert len(res.errors) == 1
    assert "Rubrica Nova" in res.errors[0]
    assert "não declara" in res.errors[0]


def test_texto_sem_espacos_nas_pontas(tmp_path: Path) -> None:
    """Achado: `nome` vem com espaços à direita (2025-07 em diante)."""
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "remuneracao").mkdir(parents=True)
    texto = (
        f"{CABECALHOS['2025-cabecalho-novo']}\n"
        "ANA TESTE          ;  ANALISTA  ;SECRETARIA   X;1.400,50;0,00;0,00;0,00;"
        "0,00;0,00;1.400,50;ATIVOS;   ;TITULAR;40;;;16/06/2025;17/06/2025\n"
    )
    (raw / "remuneracao" / "remuneracao_2025-07@20261101.csv").write_text(
        texto, encoding="utf-8"
    )
    assert converter.convert(raw, lake).errors == []
    df = _lido_em(lake, 2025, 7)
    assert df["nome_servidor"].to_list() == ["ANA TESTE"]
    assert df["nome_cargo"].to_list() == ["ANALISTA"]
    assert df["nome_orgao"].to_list() == ["SECRETARIA   X"]  # só as pontas
    assert df["situacao_funcional"].to_list() == [None]  # só espaços vira nulo
    assert df["valor_remuneracao_mes"].to_list() == [D("1400.50")]


def _lido_em(lake: Path, ano: int, mes: int) -> pl.DataFrame:
    pasta = lake / SOURCE_ID / "remuneracao" / f"ano={ano}" / f"mes={mes}"
    return pl.read_parquet(next(pasta.glob("*.parquet")))


def _zip(raw: Path, nome: str, membros: dict[str, bytes]) -> None:
    pasta = raw / "remuneracao"
    pasta.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(pasta / nome, "w") as zf:
        for membro, dados in membros.items():
            zf.writestr(membro, dados)


def test_membro_txt_identico_ao_csv_nao_e_lido(tmp_path: Path) -> None:
    """Achado: o ZIP traz `Remuneracao.csv` e `Remuneracao.txt` idênticos."""
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    dados = _csv("2025-cabecalho-novo")
    _zip(
        raw,
        "remuneracao_2025-07@20261101.zip",
        {"Remuneracao.csv": dados, "Remuneracao.txt": dados},
    )
    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    assert res.converted == 1
    assert res.skipped == 0  # o `.txt` repetido não conta como "em dia"
    assert res.warnings == []  # idêntico: sem aviso
    ds = lake / SOURCE_ID / "remuneracao"
    assert len(list(ds.rglob("*.parquet"))) == 1
    assert _lido_em(lake, 2025, 7).height == 1
    # a rodada seguinte pula o contêiner, sem abri-lo
    res2 = converter.convert(raw, lake)
    assert (res2.converted, res2.skipped, res2.errors) == (0, 1, [])


def test_membro_txt_diferente_do_csv_avisa_e_vale_o_csv(tmp_path: Path) -> None:
    """2026-05: o `.txt` de Ativos traz cabeçalho de 11 colunas sobre linhas de 18."""
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    sem_cabecalho = (LINHAS["2025-cabecalho-novo"] + "\n").encode()
    com_cabecalho_velho = (
        CABECALHOS["canonica"].encode() + b"\n" + LINHAS["2025-cabecalho-novo"].encode()
    ) + b"\n"
    _zip(
        raw,
        "remuneracao_2026-05@20261101.zip",
        {
            "RemuneracaoAtivos.csv": sem_cabecalho,
            "RemuneracaoAtivos.txt": com_cabecalho_velho,
        },
    )
    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    assert res.converted == 1
    assert len(res.warnings) == 1
    assert "RemuneracaoAtivos.txt repete RemuneracaoAtivos.csv" in res.warnings[0]
    assert "difere" in res.warnings[0]
    df = _lido_em(lake, 2026, 5)
    assert df.height == 1
    assert df["valor_total_liquido"].to_list() == [D("1200.25")]
    assert df["data_nomeacao_cargo"].to_list() == [date(2025, 6, 17)]


def test_membro_txt_sozinho_e_membros_de_outro_nome_seguem_lidos(
    tmp_path: Path,
) -> None:
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _zip(
        raw,
        "remuneracao_2023-04@20261101.zip",
        {
            "Remuneracao.txt": _csv("canonica"),
            "RemuneracaoAtivos.csv": _csv("canonica"),
            "RemuneracaoAtivos.txt": _csv("canonica"),
        },
    )
    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    assert res.converted == 2
    nomes = sorted(
        p.name for p in (lake / SOURCE_ID / "remuneracao").rglob("*.parquet")
    )
    assert nomes == [
        "remuneracao_2023-04__remuneracao.parquet",
        "remuneracao_2023-04__remuneracaoativos.parquet",
    ]


def test_membros_distintos_prefere_csv_e_nao_toca_outros(tmp_path: Path) -> None:
    zpath = tmp_path / "x.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        zf.writestr("A.TXT", b"x")
        zf.writestr("a.csv", b"x")
        zf.writestr("b.txt", b"y")
        zf.writestr("sub/a.txt", b"z")
    membros, avisos = lake_mod._membros_distintos(
        zpath, "zip", ["A.TXT", "a.csv", "b.txt", "sub/a.txt"]
    )
    assert membros == ["a.csv", "b.txt", "sub/a.txt"]
    assert len(avisos) == 1 and avisos[0][1] is False
    # fora do ZIP não há CRC: nunca se afirma diferença
    assert lake_mod._membros_distintos(zpath, "plain", [None]) == ([None], [])


def test_valor_que_nao_converte_acima_da_tolerancia_falha_com_coluna_e_exemplo(
    tmp_path: Path,
) -> None:
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "remuneracao").mkdir(parents=True)
    texto = (
        f"{CABECALHOS['canonica']}\n"
        "ANA TESTE;ANALISTA;SECRETARIA X;1.400,50;0,00;0,00;0,00;0,00;0,00;"
        "ND;ATIVOS\n"
        "BIA TESTE;ANALISTA;SECRETARIA X;1.000,00;0,00;0,00;0,00;0,00;0,00;"
        "900,00;ATIVOS\n"
    )
    (raw / "remuneracao" / "remuneracao_2024-05@20261101.csv").write_text(
        texto, encoding="utf-8"
    )
    res = converter.convert(raw, lake)
    assert res.converted == 0
    assert len(res.errors) == 1
    assert "valor_total_liquido" in res.errors[0]
    assert "ND" in res.errors[0]


def test_valor_que_nao_converte_dentro_da_tolerancia_vira_nulo_com_aviso(
    tmp_path: Path,
) -> None:
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    ruins = _muitas_linhas(raw, 3_000, 3_000)
    assert ruins == 1  # 1 em 3.000 (0,033%) está abaixo do 0,1% do contrato
    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    df = _lido_em(lake, 2024, 5)
    assert df["valor_total_liquido"].null_count() == 1
    assert len(res.warnings) == 1
    assert "valor_total_liquido: 1" in res.warnings[0]
    meta = pq.read_metadata(next((lake / SOURCE_ID).rglob("*.parquet"))).metadata
    assert meta[b"quantilica.cast_nulls"] == b'{"valor_total_liquido": 1}'


# --- revisão do conversor ----------------------------------------------------------


def _revisoes(lake: Path) -> set[bytes | None]:
    out: set[bytes | None] = set()
    for p in (lake / SOURCE_ID / "remuneracao").rglob("*.parquet"):
        out.add((pq.read_metadata(p).metadata or {}).get(META_REVISAO))
    return out


def test_revisao_declarada_so_para_o_dataset_afetado() -> None:
    assert REVISAO_DO_CONVERSOR == {"remuneracao": 2}
    assert converter.datasets() == ["remuneracao"]


def test_lake_sem_revisao_e_reconvertido_inteiro_sem_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _bruto_de_todas_as_eras(raw)
    _zip(
        raw,
        "remuneracao_2026-05@20261101.zip",
        {"Remuneracao.csv": _csv("corrente"), "Remuneracao.txt": _csv("corrente")},
    )
    total = len(CABECALHOS) + 1

    # lake como o da versão anterior: sem revisão do conversor gravada
    with monkeypatch.context() as m:
        m.setattr(lake_mod, "REVISAO_DO_CONVERSOR", {})
        r0 = converter.convert(raw, lake)
    assert r0.errors == [], r0.errors
    assert r0.converted == total
    assert _revisoes(lake) == {None}

    # sem force: reconverte todas as partições antigas do dataset
    r1 = converter.convert(raw, lake)
    assert r1.errors == [], r1.errors
    assert (r1.converted, r1.skipped) == (total, 0)
    assert _revisoes(lake) == {b"2"}
    assert not check_dataset(lake / SOURCE_ID / "remuneracao")

    # estável: a rodada seguinte pula tudo
    r2 = converter.convert(raw, lake)
    assert (r2.converted, r2.skipped, r2.errors) == (0, total, [])

    # revisão maior no futuro reconverte de novo
    with monkeypatch.context() as m:
        m.setattr(lake_mod, "REVISAO_DO_CONVERSOR", {"remuneracao": 3})
        r3 = converter.convert(raw, lake)
    assert (r3.converted, r3.skipped) == (total, 0)
    assert _revisoes(lake) == {b"3"}


def test_reconversao_troca_o_esquema_antigo_pelo_do_contrato(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sem lake misto: partição gravada com outro contrato é regravada com este."""
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _bruto_de_todas_as_eras(raw)
    ds = lake / SOURCE_ID / "remuneracao"
    antigo = contrato("remuneracao")
    texto = (
        (Path(lake_mod.__file__).parent / "contratos" / "remuneracao.columns.toml")
        .read_text(encoding="utf-8")
        .replace('"nome_servidor"', '"nome_antigo"')
        .replace("contract_version = 2", "contract_version = 1")
    )
    with monkeypatch.context() as m:
        m.setattr(lake_mod, "contrato", lambda _id: antigo.from_toml(texto))
        converter.convert(raw, lake)
    ano, mes = PERIODOS["2025-cabecalho-novo"]
    gravado = next((ds / f"ano={ano}" / f"mes={mes}").glob("*.parquet"))
    assert "nome_antigo" in pl.read_parquet(gravado).columns

    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    assert res.skipped == 0
    from quantilica.analytics.lake_tipos import match_columns

    for era, (a, m_) in PERIODOS.items():
        arquivos = list((ds / f"ano={a}" / f"mes={m_}").glob("*.parquet"))
        assert len(arquivos) == 1, era
        m = match_columns(contrato("remuneracao"), CABECALHOS[era].split(";"))
        esperadas = [f.name for src, f in m.pairs if src is not None]
        assert list(pl.read_parquet_schema(arquivos[0])) == esperadas, era


# --- perdas de valor em vários lotes -------------------------------------------------


def _muitas_linhas(raw: Path, linhas: int, a_cada: int) -> int:
    """Membro com muitas linhas e um valor ruim a cada `a_cada`; devolve quantos."""
    (raw / "remuneracao").mkdir(parents=True, exist_ok=True)
    corpo = []
    ruins = 0
    for i in range(linhas):
        ruim = i % a_cada == a_cada - 1
        ruins += ruim
        liquido = "ND" if ruim else "1.200,25"
        corpo.append(
            f"PESSOA {i};ANALISTA;SECRETARIA X;1.400,50;0,00;0,00;0,00;0,00;0,00;"
            f"{liquido};ATIVOS"
        )
    texto = CABECALHOS["canonica"] + "\n" + "\n".join(corpo) + "\n"
    (raw / "remuneracao" / "remuneracao_2024-05@20261101.csv").write_text(
        texto, encoding="utf-8"
    )
    return ruins


def test_contagem_de_perdas_e_exata_em_arquivo_grande(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A contagem de ``cast_nulls`` é a do arquivo inteiro e igual em toda rodada."""
    raw = tmp_path / "raw"
    ruins = _muitas_linhas(raw, 300_000, 25_000)
    assert ruins == 12
    for rodada in range(2):
        caplog.clear()
        res = converter.convert(raw, tmp_path / f"lake{rodada}")
        assert res.errors == [], res.errors
        assert len(res.warnings) == 1
        assert f"valor_total_liquido: {ruins}" in res.warnings[0], res.warnings
        avisos = [r for r in caplog.records if r.levelname == "WARNING"]
        assert [r.name for r in avisos] == [lake_mod.logger.name], avisos
