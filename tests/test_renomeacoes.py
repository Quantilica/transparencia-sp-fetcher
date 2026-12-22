"""Testes da regra de renomeação do bruto de transparencia-sp."""

from __future__ import annotations

import pytest

from transparencia_sp_fetcher.renomeacoes import renomear


@pytest.mark.parametrize(
    ("antigo", "esperado"),
    [
        (
            "transparencia-sp/corrente/remuneracao_corrente@20261221.csv",
            "transparencia-sp/remuneracao-corrente/remuneracao-corrente@20261221.csv",
        ),
        (
            "transparencia-sp/corrente/remuneracao_corrente.csv",
            "transparencia-sp/remuneracao-corrente/remuneracao-corrente.csv",
        ),
        (
            "transparencia-sp/historico/remuneracao_2023-04@20260521.zip",
            "transparencia-sp/remuneracao-historico/"
            "remuneracao-historico_2023-04@20260521.zip",
        ),
        (
            "transparencia-sp/rar/remuneracao_rar_2012-06@20130805.rar",
            "transparencia-sp/remuneracao-rar/remuneracao-rar_2012-06@20130805.rar",
        ),
        (
            "transparencia-sp/derivados/remuneracao_2012-06@20240903.parquet",
            "transparencia-sp/remuneracao-derivados/"
            "remuneracao-derivados_2012-06@20240903.parquet",
        ),
        (
            "transparencia-sp/dicionario/dicionario_remuneracao@20261221.xlsx",
            "transparencia-sp/_documentacao/dicionario_remuneracao@20261221.xlsx",
        ),
    ],
)
def test_renomear_e_idempotente(antigo: str, esperado: str) -> None:
    assert renomear(antigo) == esperado
    assert renomear(esperado) is None


@pytest.mark.parametrize(
    "caminho",
    [
        "outra-fonte/corrente/remuneracao_corrente@20261221.csv",
        "transparencia-sp/remuneracao-historico/"
        "remuneracao-historico_2023-04@20260521.zip",
        "transparencia-sp/_documentacao/dicionario_remuneracao@20261221.xlsx",
        "transparencia-sp/corrente",
    ],
)
def test_caminhos_fora_ou_ja_novos_retornam_none(caminho: str) -> None:
    assert renomear(caminho) is None


@pytest.mark.parametrize(
    "invalido",
    [
        "transparencia-sp/corrente/estranho.csv",
        "transparencia-sp/corrente/2026/remuneracao_corrente@20261221.csv",
        "transparencia-sp/historico/remuneracao_2023-13@20260521.zip",
        "transparencia-sp/historico/remuneracao_2023-04.rar",
        "transparencia-sp/rar/remuneracao_2012-06@20130805.rar",
        "transparencia-sp/derivados/outro_2012-06@20240903.parquet",
        "transparencia-sp/dicionario/leia-me.txt",
    ],
)
def test_caminho_invalido_sob_pasta_legada_levanta_erro(invalido: str) -> None:
    with pytest.raises(ValueError):
        renomear(invalido)
