"""Regra de renomeação do bruto de transparencia-sp (``quantilica.renomeacoes``).

Mapeia as cinco pastas anteriores à convenção do identificador de dataset para as
pastas-parte de ``remuneracao`` e ``_documentacao``:

- ``corrente/remuneracao_corrente[@<c>].csv`` ->
  ``remuneracao-corrente/remuneracao-corrente[@<c>].csv``;
- ``historico/remuneracao_<AAAA-MM>[@<c>].zip`` ->
  ``remuneracao-historico/remuneracao-historico_<AAAA-MM>[@<c>].zip``;
- ``rar/remuneracao_rar_<AAAA-MM>[@<c>].rar`` ->
  ``remuneracao-rar/remuneracao-rar_<AAAA-MM>[@<c>].rar``;
- ``derivados/remuneracao_<AAAA-MM>[@<c>].parquet`` ->
  ``remuneracao-derivados/remuneracao-derivados_<AAAA-MM>[@<c>].parquet``;
- ``dicionario/dicionario_remuneracao[@<c>].xlsx`` ->
  ``_documentacao/dicionario_remuneracao[@<c>].xlsx``.

O carimbo ``@AAAAMMDD`` (com hora opcional) é preservado exatamente como veio.
Caminhos já na convenção nova ou de outra fonte devolvem ``None`` (idempotente).
Caminho desconhecido sob uma pasta legada levanta ``ValueError``.
"""

from __future__ import annotations

import re

SOURCE_ID = "transparencia-sp"

PASTAS: dict[str, str] = {
    "corrente": "remuneracao-corrente",
    "historico": "remuneracao-historico",
    "rar": "remuneracao-rar",
    "derivados": "remuneracao-derivados",
    "dicionario": "_documentacao",
}
"""Pasta legada -> pasta nova."""

_CARIMBO = r"(?P<carimbo>@\d{8}(?:T\d{6})?)?"
_PERIODO = r"(?P<periodo>(?:19|20)\d{2}-(?:0[1-9]|1[0-2]))"

_REGRAS: dict[str, tuple[re.Pattern[str], str]] = {
    "corrente": (
        re.compile(rf"^remuneracao_corrente{_CARIMBO}\.(?P<ext>csv)$", re.IGNORECASE),
        "remuneracao-corrente",
    ),
    "historico": (
        re.compile(
            rf"^remuneracao_{_PERIODO}{_CARIMBO}\.(?P<ext>zip)$", re.IGNORECASE
        ),
        "remuneracao-historico",
    ),
    "rar": (
        re.compile(
            rf"^remuneracao_rar_{_PERIODO}{_CARIMBO}\.(?P<ext>rar)$", re.IGNORECASE
        ),
        "remuneracao-rar",
    ),
    "derivados": (
        re.compile(
            rf"^remuneracao_{_PERIODO}{_CARIMBO}\.(?P<ext>parquet)$", re.IGNORECASE
        ),
        "remuneracao-derivados",
    ),
    "dicionario": (
        re.compile(
            rf"^dicionario_remuneracao{_CARIMBO}\.(?P<ext>xlsx)$", re.IGNORECASE
        ),
        "dicionario_remuneracao",
    ),
}


def renomear(caminho: str) -> str | None:
    """Caminho novo do arquivo do bruto de transparencia-sp, ou ``None`` se não muda.

    Args:
        caminho: ``original_path`` relativo à raiz do bruto, por exemplo
            ``transparencia-sp/historico/remuneracao_2023-04@20260521.zip``.

    Raises:
        ValueError: O arquivo está numa pasta legada, mas o nome ou a
            profundidade fogem do padrão conhecido.
    """
    partes = caminho.split("/")
    if len(partes) < 3 or partes[0] != SOURCE_ID:
        return None
    pasta = partes[1]
    regra = _REGRAS.get(pasta)
    if regra is None:
        return None
    if len(partes) != 3:
        raise ValueError(
            f"Caminho fora do padrão em {pasta}/: {'/'.join(partes[1:])!r}"
        )
    padrao, prefixo = regra
    achado = padrao.match(partes[2])
    if achado is None:
        raise ValueError(
            f"Caminho fora do padrão em {pasta}/: {'/'.join(partes[1:])!r}"
        )
    periodo = achado.groupdict().get("periodo")
    base = f"{prefixo}_{periodo}" if periodo else prefixo
    carimbo = achado["carimbo"] or ""
    ext = achado["ext"].lower()
    return f"{SOURCE_ID}/{PASTAS[pasta]}/{base}{carimbo}.{ext}"
