"""Eras de cabeçalho, texto sem espaços nas pontas, membro repetido e revisão."""

from __future__ import annotations

import zipfile
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq
import pytest
from quantilica.analytics.lake import check_dataset

from transparencia_sp_fetcher import lake as lake_mod
from transparencia_sp_fetcher.lake import (
    ERAS,
    ESQUEMA,
    REVISAO_DO_CONVERSOR,
    SOURCE_ID,
    _era_do_arquivo,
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


def test_esquema_canonico_e_o_das_eras() -> None:
    destinos = {d for mapa in ERAS.values() for d in mapa.values()}
    assert destinos <= set(ESQUEMA), destinos - set(ESQUEMA)
    valores = [c for c, t in ESQUEMA.items() if t == pl.Float64]
    assert valores == [
        "remuneracao_do_mes",
        "remuneracao_do_mes_com_abono_e_redutor",
        "ferias_e_13o_salario",
        "pagamentos_eventuais",
        "licenca_premio_indenizada",
        "abono_permanencia_outras_indenizacoes",
        "redutor_salarial",
        "total_bruto",
        "total_liquido_r",
    ]


def test_toda_era_sai_com_as_mesmas_colunas_tipos_e_nomes(tmp_path: Path) -> None:
    """Achado: as colunas mudavam de nome por era (32 colunas no dataset)."""
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _bruto_de_todas_as_eras(raw)
    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    assert res.converted == len(CABECALHOS)
    assert not check_dataset(lake / SOURCE_ID / "remuneracao")

    for era in CABECALHOS:
        df = _lido(lake, era)
        # `ano` e `mes` são a partição (a coluna igual a ela não é gravada)
        assert df.columns == list(ESQUEMA), era
        assert dict(df.schema) == ESQUEMA, era
        # TOTDOMES e TOTMES_FINAL incluem o abono e o redutor: coluna própria, e a
        # remuneração do mês pura só existe de 2016-06 em diante
        antiga = era in ("2012-totais", "2012-totais-final")
        assert df["remuneracao_do_mes"].to_list() == [None if antiga else 1400.50], era
        assert df["remuneracao_do_mes_com_abono_e_redutor"].to_list() == [
            1400.50 if antiga else None
        ], era
        assert df["nome"].to_list() == ["ANA TESTE"], era

    # o mesmo conteúdo, em cada era, no mesmo nome de coluna
    assert _lido(lake, "2012-totais")["total_bruto"].to_list() == [1600.0]
    assert _lido(lake, "2012-totais-final")["total_liquido_r"].to_list() == [1200.25]
    parcelas = _lido(lake, "2016-parcelas")
    assert parcelas["ferias_e_13o_salario"].to_list() == [100.0]
    assert parcelas["pagamentos_eventuais"].to_list() == [200.0]
    assert parcelas["licenca_premio_indenizada"].to_list() == [300.0]
    assert parcelas["abono_permanencia_outras_indenizacoes"].to_list() == [400.0]
    assert parcelas["redutor_salarial"].to_list() == [-50.0]
    assert parcelas["total_liquido_r"].to_list() == [1200.25]
    assert parcelas["total_bruto"].to_list() == [None]  # a era não publica
    # `SITUAÇÃO` de 2019 a 2021 tem os valores de `GRUPO`
    situacao = _lido(lake, "2019-situacao")
    assert situacao["grupo"].to_list() == ["ATIVOS"]
    assert situacao["situacao_funcional"].to_list() == [None]
    novo = _lido(lake, "2025-cabecalho-novo")
    assert novo["total_liquido_r"].to_list() == [1200.25]
    assert novo["situacao_funcional"].to_list() == ["EM EXERCICIO"]
    assert novo["cpf"].to_list() == [None]
    corrente = _lido(lake, "corrente")
    assert corrente["cpf"].to_list() == ["***.123.456-**"]
    assert corrente["situacao_funcional"].to_list() == ["EM EXERCICIO"]
    assert corrente["jornada_de_trabalho"].to_list() == ["40"]
    assert corrente["data_de_ingresso"].to_list() == ["16/06/2025"]
    assert corrente["data_de_nomeacao_no_cargo"].to_list() == ["17/06/2025"]


def test_o_dataset_une_as_eras_sem_colunas_a_mais(tmp_path: Path) -> None:
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _bruto_de_todas_as_eras(raw)
    assert converter.convert(raw, lake).errors == []
    todos = pl.read_parquet(
        lake / SOURCE_ID / "remuneracao" / "**" / "*.parquet", hive_partitioning=False
    )
    assert todos.columns == list(ESQUEMA)
    assert todos.height == len(CABECALHOS)


def test_cada_era_e_reconhecida_pelo_cabecalho() -> None:
    def colunas(era: str) -> list[str]:
        return [lake_mod._norm_col(c) for c in CABECALHOS[era].split(";")]

    for nome, mapa in ERAS.items():
        assert _era_do_arquivo(colunas(nome)) == mapa, nome
    assert _era_do_arquivo(colunas("canonica")) == {}
    # `totliq_final` é de duas eras; vale a que casa com mais colunas
    assert _era_do_arquivo(colunas("2012-totais-final")) == ERAS["2012-totais-final"]


def test_destino_que_o_arquivo_ja_tem_nao_e_sobrescrito() -> None:
    """Arquivo com `remuneracao` e `remuneracao_do_mes`: sem colisão de nomes."""
    mapa = _era_do_arquivo(["nome", "remuneracao", "remuneracao_do_mes", "redutor"])
    assert "remuneracao" not in mapa
    assert mapa["redutor"] == "redutor_salarial"


def test_coluna_desconhecida_nao_se_perde(tmp_path: Path) -> None:
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    (raw / "remuneracao").mkdir(parents=True)
    (raw / "remuneracao" / "remuneracao_2024-05@20261101.csv").write_text(
        "Nome;Rubrica Nova;Valor Liquido Novo\nANA TESTE;texto;1.234,50\n",
        encoding="utf-8",
    )
    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    df = pl.read_parquet(
        next((lake / SOURCE_ID / "remuneracao" / "ano=2024").rglob("*.parquet"))
    )
    assert df.columns == [*ESQUEMA, "rubrica_nova", "valor_liquido_novo"]
    assert df["rubrica_nova"].to_list() == ["texto"]
    assert df["valor_liquido_novo"].to_list() == [1234.5]  # valor em reais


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
    assert df["nome"].to_list() == ["ANA TESTE"]
    assert df["cargo"].to_list() == ["ANALISTA"]
    assert df["orgao"].to_list() == ["SECRETARIA   X"]  # só as pontas
    assert df["situacao_funcional"].to_list() == [None]  # só espaços vira nulo
    assert df["remuneracao_do_mes"].to_list() == [1400.5]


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
    assert df["total_liquido_r"].to_list() == [1200.25]
    assert df["data_de_nomeacao_no_cargo"].to_list() == ["17/06/2025"]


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


def test_valor_em_reais_que_nao_converte_vira_nulo_com_aviso(tmp_path: Path) -> None:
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
    assert res.errors == [], res.errors
    df = _lido_em(lake, 2024, 5)
    assert df["total_liquido_r"].to_list() == [None, 900.0]
    assert len(res.warnings) == 1
    assert "total_liquido_r: 1" in res.warnings[0]


# --- revisão do conversor ----------------------------------------------------------


def _revisoes(lake: Path) -> set[bytes | None]:
    out: set[bytes | None] = set()
    for p in (lake / SOURCE_ID / "remuneracao").rglob("*.parquet"):
        out.add((pq.read_metadata(p).metadata or {}).get(META_REVISAO))
    return out


def test_revisao_declarada_so_para_o_dataset_afetado() -> None:
    assert REVISAO_DO_CONVERSOR == {"remuneracao": 1}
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
    assert _revisoes(lake) == {b"1"}
    assert not check_dataset(lake / SOURCE_ID / "remuneracao")

    # estável: a rodada seguinte pula tudo
    r2 = converter.convert(raw, lake)
    assert (r2.converted, r2.skipped, r2.errors) == (0, total, [])

    # revisão maior no futuro reconverte de novo
    with monkeypatch.context() as m:
        m.setattr(lake_mod, "REVISAO_DO_CONVERSOR", {"remuneracao": 2})
        r3 = converter.convert(raw, lake)
    assert (r3.converted, r3.skipped) == (total, 0)
    assert _revisoes(lake) == {b"2"}


def test_reconversao_troca_o_esquema_antigo_pelo_canonico(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sem lake misto: partição gravada com colunas da era é regravada no esquema."""
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _bruto_de_todas_as_eras(raw)
    ano, mes = PERIODOS["2025-cabecalho-novo"]
    ds = lake / SOURCE_ID / "remuneracao"
    # grava a partição à moda antiga: nomes do cabeçalho, sem revisão
    with monkeypatch.context() as m:
        m.setattr(lake_mod, "REVISAO_DO_CONVERSOR", {})
        m.setattr(lake_mod, "ERAS", {})
        m.setattr(lake_mod, "ESQUEMA", {})
        converter.convert(raw, lake)
    antigo = next((ds / f"ano={ano}" / f"mes={mes}").glob("*.parquet"))
    assert "rendimento_liquido" in pl.read_parquet(antigo).columns

    res = converter.convert(raw, lake)
    assert res.errors == [], res.errors
    assert res.skipped == 0
    for era, (a, m_) in PERIODOS.items():
        pasta = ds / f"ano={a}" / f"mes={m_}"
        arquivos = list(pasta.glob("*.parquet"))
        assert len(arquivos) == 1, era
        assert list(pl.read_parquet_schema(arquivos[0])) == list(ESQUEMA), era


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


def test_contagem_de_perdas_e_exata_com_varios_lotes_em_paralelo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """O resolver zera `cast_failures` a cada `resolve()`: com lotes em paralelo e um
    resolver só a contagem variava de rodada para rodada (perda sem aviso)."""
    lotes: list[int] = []

    class Contador(lake_mod.EraSchemaResolver):
        def resolve(self, df, *a, **k):  # type: ignore[override]
            lotes.append(df.height)
            return super().resolve(df, *a, **k)

    monkeypatch.setattr(lake_mod, "EraSchemaResolver", Contador)
    raw = tmp_path / "raw"
    ruins = _muitas_linhas(raw, 300_000, 2_500)
    assert ruins == 120
    for rodada in range(3):
        lotes.clear()
        caplog.clear()
        res = converter.convert(raw, tmp_path / f"lake{rodada}")
        assert res.errors == [], res.errors
        assert len(lotes) > 3, lotes  # a conversão passou por vários lotes
        assert len(res.warnings) == 1
        assert f"total_liquido_r: {ruins}" in res.warnings[0], res.warnings
        # um aviso agregado por arquivo, e nenhuma linha por lote do resolver
        avisos = [r for r in caplog.records if r.levelname == "WARNING"]
        assert [r.name for r in avisos] == [lake_mod.logger.name], avisos
        assert f"total_liquido_r: {ruins}" in avisos[0].getMessage()
