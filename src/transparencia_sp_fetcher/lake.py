"""Universal Hive Parquet Lake converter for transparencia-sp-fetcher.

O Parquet é tipado (``quantilica.schema_version`` 2). O dataset ``remuneracao`` tem um
contrato de colunas, empacotado em ``contratos/remuneracao.columns.toml`` e lido por
:func:`contrato`: ele dá o nome de cada coluna do lake, casa com ela os cabeçalhos de
todas as eras da fonte (``nome_na_fonte``) e diz como cada valor é lido (datas
``DD/MM/AAAA``, reais com vírgula decimal e milhar com ponto). Uma coluna do arquivo
que o contrato não declara é erro, e um valor que não converte, acima da tolerância
do contrato, também.
"""

from __future__ import annotations

import codecs
import csv
import logging
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from collections.abc import Collection, Generator, Iterable, Iterator, Sequence
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path, PurePosixPath

try:
    import polars as pl
    import pyarrow.parquet as pq
    from pyarrow import ArrowException
    from quantilica.analytics.lake import (
        META_FILE_KEY,
        ConvertResult,
        LakeWriter,
        footer_from_metadata,
        output_id,
    )
    from quantilica.analytics.lake_comum import load_packaged_contract, one_line
    from quantilica.analytics.schema import DataContract
    from quantilica.core.lake import (
        SCHEMA_VERSION,
        DatasetDescriptor,
        Planned,
        composite_file_key,
        dataset_lock,
        file_key,
        partition_dir,
        partition_types_for,
        select_current,
    )
except ImportError as exc:
    raise ImportError(
        "transparencia_sp_fetcher.lake requer o extra 'analysis': "
        "uv add 'transparencia-sp-fetcher[analysis]' "
        "--index https://index.quantilica.com/simple/"
    ) from exc

from transparencia_sp_fetcher import __version__
from transparencia_sp_fetcher.renomeacoes import PASTAS, renomear

logger = logging.getLogger(__name__)

SOURCE_ID = "transparencia-sp"
DATASETS = ["remuneracao"]
PARTES: dict[str, list[str]] = {
    "remuneracao": [
        "remuneracao-corrente",
        "remuneracao-historico",
        "remuneracao-rar",
        "remuneracao-derivados",
    ]
}

# REMOVER o bloco de nomes legados abaixo (``_PASTAS_NOVAS``,
# ``_identidade_transicao``, ``nomes_novos_presentes``, ``superado_por_nome_novo``
# e seus usos em ``inventory`` e ``convert``) e ``tests/test_lake_nomes_legados.py``
# quando o bruto de toda instalação estiver renomeado pela regra de ``renomeacoes``.
_PASTAS_NOVAS = frozenset(PASTAS.values())


def _identidade_transicao(relative: Path) -> tuple[str, str] | None:
    """``(pasta_nova, file_key)`` para deduplicar nomes legados e novos na troca."""
    partes = relative.parts
    if len(partes) != 2:
        return None
    pasta, nome = partes
    if pasta in _PASTAS_NOVAS:
        return pasta, file_key(nome).lower()
    if pasta not in PASTAS:
        return None
    try:
        novo = renomear("/".join((SOURCE_ID, pasta, nome)))
    except ValueError:
        return None
    if novo is None:
        return None
    _, nova_pasta, nome_novo = novo.split("/")
    return nova_pasta, file_key(nome_novo).lower()


def nomes_novos_presentes(arquivos: Iterable[Path]) -> set[tuple[str, str]]:
    """Identidades dos arquivos já presentes nas pastas novas."""
    presentes: set[tuple[str, str]] = set()
    for rel in arquivos:
        if len(rel.parts) == 2 and rel.parts[0] in _PASTAS_NOVAS:
            ident = _identidade_transicao(rel)
            if ident is not None:
                presentes.add(ident)
    return presentes


def superado_por_nome_novo(relative: Path, presentes: set[tuple[str, str]]) -> bool:
    """Se o arquivo legado já tem o equivalente no caminho novo."""
    if len(relative.parts) != 2 or relative.parts[0] not in PASTAS:
        return False
    return _identidade_transicao(relative) in presentes


def _e_auxiliar(path: Path) -> bool:
    """Arquivo de documentação (pasta ``_documentacao/`` ou nome auxiliar)."""
    return "_documentacao" in path.parts or _is_auxiliary(path.name)


CONTRACTS_PACKAGE = "transparencia_sp_fetcher"
# Corte, em caracteres, da mensagem de erro de um arquivo no relatório da conversão.
ERROR_LIMIT = 1200
CONTRACTS_DIR = "contratos"
CONTRACT_SUFFIX = ".columns.toml"


def contrato(dataset_id: str) -> DataContract:
    """Contrato de colunas empacotado de ``dataset_id`` (em cache).

    O contrato é ``contratos/<dataset_id>.columns.toml`` dentro do pacote, lido por
    :mod:`importlib.resources` para funcionar também a partir de um wheel.

    Raises:
        FileNotFoundError: O dataset não tem contrato empacotado.
        ContratoInvalido: O contrato quebra as regras de um contrato tipado.
    """
    return load_packaged_contract(
        CONTRACTS_PACKAGE,
        dataset_id,
        directory=CONTRACTS_DIR,
        suffix=CONTRACT_SUFFIX,
    )


#: Revisão do que o conversor grava, por dataset: sobe quando a mudança não toca o
#: bruto, só o nome ou o tipo das colunas (ou o que vira saída). O ``LakeWriter``
#: grava a revisão em cada Parquet e, com ``if_converter_older``, reconverte sozinho
#: no build seguinte o que foi gravado com revisão menor (ausente vale 0), sem
#: ``--force``. Dataset fora do mapa não declara revisão e nada muda para ele.
#:
#: 1: colunas harmonizadas entre as eras da fonte, texto sem espaços nas pontas e
#: membro ``.txt`` repetido do ``.csv`` não lido.
#: 2: Parquet tipado pelo contrato de colunas (nomes descritivos, datas, ``decimal``).
#: 3: um mês só entra uma vez (RAR repetido pelo ZIP do histórico e arquivos por grupo
#: repetidos pelo consolidado ficam de fora) e contêiner com conteúdo de outro mês não
#: é gravado.
#: Mudar de novo nome, tipo ou conjunto de colunas pede subir o valor aqui.
#:
#: Atenção: ``remuneracao`` tem cerca de 1 milhão de linhas por mês e 14 anos de
#: série; subir a revisão reconverte tudo no build seguinte, sem interruptor.
REVISAO_DO_CONVERSOR: dict[str, int] = {"remuneracao": 3}


class RarUnavailableError(RuntimeError):
    """Leitura de RAR indisponível neste ambiente (sem libarchive nem 7-Zip com RAR)."""


_RAR_SIGNATURE = b"Rar!\x1a\x07"
_CHUNK = 1 << 20
_MEMBER_SUFFIXES = (".csv", ".txt")
#: Codificação por contêiner, em ordem de tentativa (decodificação estrita).
#: RAR antigo: latin-1 (CRLF, sem BOM); ZIP/CSV atuais: UTF-8 com BOM.
_ENCODINGS = {
    "rar": ("latin-1",),
    "zip": ("utf-8-sig", "cp1252"),
    "plain": ("utf-8-sig", "cp1252"),
}


_RAR_HELP = (
    "Ler a série antiga (RAR) requer UMA destas opções: (1) o pacote 'libarchive-c' "
    "e a biblioteca libarchive do sistema (Fedora: libarchive; Debian/Ubuntu: "
    "libarchive13), com `uv add 'transparencia-sp-fetcher[rar]'`; ou (2) o 7-Zip "
    "oficial com codec RAR (7z/7z.exe no PATH ou em %ProgramFiles%\\7-Zip; "
    "QUANTILICA_7Z aponta outro executável). O 7zip do Fedora não tem codec RAR."
)
#: Mensagens do 7-Zip para arquivo que ele não abre (sem codec RAR, ou arquivo ruim).
_SEVENZIP_NOT_ARCHIVE = re.compile(
    r"can ?not open the file as archive|is not archive|unsupported", re.IGNORECASE
)


def _libarchive():
    """Importa ``libarchive-c`` com erro claro quando ele ou a lib do sistema faltam."""
    try:
        import libarchive
    except (ImportError, OSError) as exc:
        raise RarUnavailableError(
            f"libarchive indisponível ({exc}). {_RAR_HELP}"
        ) from exc
    return libarchive


def _sevenzip() -> str | None:
    """Executável do 7-Zip: ``QUANTILICA_7Z``, PATH (7z/7z.exe/7zz) ou ProgramFiles."""
    override = os.environ.get("QUANTILICA_7Z")
    if override:
        return override
    for exe in ("7z", "7z.exe", "7zz"):
        found = shutil.which(exe)
        if found:
            return found
    for var in ("ProgramFiles", "ProgramW6432"):
        base = os.environ.get(var)
        if base:
            candidate = Path(base) / "7-Zip" / "7z.exe"
            if candidate.is_file():
                return str(candidate)
    return None


def _rar_backend() -> tuple[str, object]:
    """``("libarchive", módulo)`` se houver; senão ``("7z", executável)``.

    Sem nenhum dos dois: ``RarUnavailableError`` (texto cita as duas saídas).
    """
    try:
        return "libarchive", _libarchive()
    except RarUnavailableError as exc:
        exe = _sevenzip()
        if exe is None:
            raise RarUnavailableError(
                f"{exc} Nenhum executável 7z encontrado."
            ) from exc
        return "7z", exe


def _sevenzip_error(exe: str, path: Path, detail: str) -> RuntimeError:
    detail = detail.strip()
    if _SEVENZIP_NOT_ARCHIVE.search(detail):
        return RarUnavailableError(
            f"{exe} não abriu {path.name} ({detail}): o 7z sem codec RAR (como o do "
            f"Fedora) ou o arquivo está corrompido. {_RAR_HELP}"
        )
    return RuntimeError(f"{exe} falhou em {path.name}: {detail}")


def _sevenzip_entries(exe: str, path: Path) -> list[dict[str, str]]:
    """Campos de cada membro-arquivo (sem pastas) via ``7z l -slt -ba``."""
    proc = subprocess.run(
        [exe, "l", "-slt", "-ba", "-sccUTF-8", "-y", "--", str(path)],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        check=False,
    )
    out = proc.stdout.decode("utf-8")
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace")
        raise _sevenzip_error(
            exe, path, f"{err}\n{out}".strip() or f"código {proc.returncode}"
        )
    entries: list[dict[str, str]] = []
    for block in re.split(r"\r?\n\r?\n", out):
        fields: dict[str, str] = {}
        for line in block.splitlines():
            key, sep, value = line.partition(" = ")
            if sep:
                fields.setdefault(key.strip(), value)
        if "Path" not in fields:
            continue
        attrs = fields.get("Attributes", "").split()
        if fields.get("Folder") == "+" or any(a[:1] in "Dd" for a in attrs):
            continue
        entries.append(fields)
    return entries


def _sevenzip_list(exe: str, path: Path) -> list[str]:
    """Caminhos dos membros-arquivo (sem pastas)."""
    return [fields["Path"] for fields in _sevenzip_entries(exe, path)]


def _sevenzip_chunks(exe: str, path: Path, name: str) -> Iterator[bytes]:
    """Membro em blocos via ``7z e -so`` (stdout em streaming; stderr em arquivo)."""
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(
            [exe, "e", "-so", "-bd", "-y", "-spd", "-sccUTF-8", "--", str(path), name],
            stdout=subprocess.PIPE,
            stderr=err,
            stdin=subprocess.DEVNULL,
        )
        assert proc.stdout is not None
        total = 0
        try:
            while chunk := proc.stdout.read(_CHUNK):
                total += len(chunk)
                yield chunk
        finally:
            proc.stdout.close()
            rc = proc.wait()
        if rc != 0:
            err.seek(0)
            detail = err.read().decode("utf-8", errors="replace")
            raise _sevenzip_error(exe, path, detail or f"código {rc}")
        if total == 0:
            # 7z devolve 0 sem erro quando o nome não casa com nenhum membro
            raise FileNotFoundError(f"membro {name!r} ausente ou vazio em {path.name}")


def _container_kind(path: Path) -> str:
    """Tipo do arquivo pela assinatura (nunca pela extensão)."""
    with open(path, "rb") as fh:
        head = fh.read(8)
    if head.startswith(b"PK"):
        return "zip"
    if head.startswith(_RAR_SIGNATURE):
        return "rar"
    return "plain"


def _is_data_member(name: str) -> bool:
    return name.lower().endswith(_MEMBER_SUFFIXES)


def _member_names(path: Path, kind: str) -> list[str | None]:
    """Nomes dos membros de dados; ``[None]`` para CSV/TXT solto."""
    if kind == "zip":
        with zipfile.ZipFile(path) as zf:
            return [
                i.filename
                for i in zf.infolist()
                if not i.is_dir() and _is_data_member(i.filename)
            ]
    if kind == "rar":
        backend, tool = _rar_backend()
        if backend == "7z":
            return [n for n in _sevenzip_list(str(tool), path) if _is_data_member(n)]
        with tool.file_reader(str(path)) as archive:  # type: ignore[attr-defined]
            return [
                e.pathname
                for e in archive
                if not e.isdir and _is_data_member(e.pathname)
            ]
    return [None] if path.suffix.lower() in _MEMBER_SUFFIXES else []


def _member_chunks(
    path: Path, kind: str, name: str | None
) -> Generator[bytes, None, None]:
    """Bytes do membro em blocos (streaming: nunca o membro inteiro em memória)."""
    if kind == "zip":
        with zipfile.ZipFile(path) as zf, zf.open(name or "") as fh:
            while chunk := fh.read(_CHUNK):
                yield chunk
    elif kind == "rar":
        backend, tool = _rar_backend()
        if backend == "7z":
            yield from _sevenzip_chunks(str(tool), path, name or "")
            return
        with tool.file_reader(str(path)) as archive:  # type: ignore[attr-defined]
            for entry in archive:
                if entry.pathname == name:
                    yield from entry.get_blocks(_CHUNK)
                    return
        raise FileNotFoundError(f"membro {name!r} ausente em {path.name}")
    else:
        with open(path, "rb") as fh:
            while chunk := fh.read(_CHUNK):
                yield chunk


def _transcode_to_utf8(chunks: Iterable[bytes], dest: Path, encoding: str) -> None:
    """Decodifica em streaming (estrito) e grava UTF-8 sem BOM."""
    decoder = codecs.getincrementaldecoder(encoding)(errors="strict")
    with open(dest, "w", encoding="utf-8", newline="") as out:
        for chunk in chunks:
            out.write(decoder.decode(chunk))
        out.write(decoder.decode(b"", final=True))


@contextmanager
def _member_as_utf8(
    path: Path, kind: str, name: str | None, content: bytes | None = None
) -> Iterator[Path]:
    """CSV do membro em UTF-8 num diretório temporário.

    ``QUANTILICA_LAKE_SCRATCH`` move o temporário para outro disco. Byte inválido na
    última codificação da lista vira erro (sem ``errors="replace"``). ``content``,
    quando dado, são os bytes do membro já lidos (não os lê de novo do arquivo).
    """
    attempts = _ENCODINGS[kind]
    with tempfile.TemporaryDirectory(
        dir=os.environ.get("QUANTILICA_LAKE_SCRATCH") or None
    ) as tmp:
        dest = Path(tmp) / "membro.csv"
        for idx, enc in enumerate(attempts):
            try:
                chunks = (
                    [content]
                    if content is not None
                    else _member_chunks(path, kind, name)
                )
                _transcode_to_utf8(chunks, dest, enc)
                break
            except UnicodeDecodeError:
                if idx == len(attempts) - 1:
                    raise
        yield dest


_PERIODO_RE = re.compile(r"(?<!\d)((?:19|20)\d{2})[-_](0[1-9]|1[0-2])(?!\d)")
_CARIMBO_RE = re.compile(r"@((?:19|20)\d{2})(0[1-9]|1[0-2])[0-3]\d")


def _extract_year_month(filename: str) -> tuple[int, int] | None:
    """Período (ano, mês) de um arquivo bruto, ou ``None`` se não for inferível.

    O período vem do nome (``..._2024-05@...``). Só o arquivo **corrente**, que não
    tem mês de referência no conteúdo, usa o mês do carimbo ``@AAAAMMDD`` (data de
    ``Last-Modified``). Sem nenhum dos dois não há padrão: o chamador conta erro.
    """
    base, _, stamp = filename.partition("@")
    m = _PERIODO_RE.search(base)
    if m:
        return int(m.group(1)), int(m.group(2))
    if "corrente" in base.lower():
        c = _CARIMBO_RE.search("@" + stamp)
        if c:
            return int(c.group(1)), int(c.group(2))
    return None


_AUXILIARY_RE = re.compile(r"^(dicionario|leiame|leia_me|readme)", re.IGNORECASE)


def _is_auxiliary(filename: str) -> bool:
    """Arquivo que acompanha a série mas não é dado mensal (dicionário, leia-me).

    Não tem período, não vira partição ``ano/mes`` e não é erro.
    """
    base = unicodedata.normalize("NFKD", filename.partition("@")[0])
    base = base.encode("ascii", "ignore").decode("ascii")
    return bool(_AUXILIARY_RE.match(base))


def _derivado_de_mes_convertido(
    f: Path, meses_com_conteiner: set[tuple[int, int]]
) -> bool:
    """Parquet do acervo cujo mês o conversor já lê de um contêiner vigente."""
    period = _extract_year_month(f.name)
    return period is not None and period in meses_com_conteiner


def _is_ragged_error(exc: BaseException) -> bool:
    return "more fields than defined" in str(exc)


def repair_ragged_csv(src: Path, dst: Path) -> int:
    """Reescreve ``src`` juntando os campos excedentes na última coluna.

    Critério: o número de colunas é o do cabeçalho; numa linha com mais campos, os
    excedentes são unidos, com ``;``, ao último campo (texto com separador
    embutido). A leitura respeita aspas e uma linha continua sendo um registro:
    nenhuma é descartada nem truncada. Devolve quantas linhas foram alteradas.
    """
    changed = 0
    with (
        open(src, encoding="utf-8", newline="") as fin,
        open(dst, "w", encoding="utf-8", newline="") as fout,
    ):
        reader = csv.reader(fin, delimiter=";")
        writer = csv.writer(fout, delimiter=";", lineterminator="\n")
        header = next(reader, None)
        if header is None:
            return 0
        width = len(header)
        writer.writerow(header)
        for row in reader:
            if len(row) > width:
                row = [*row[: width - 1], ";".join(row[width - 1 :])]
                changed += 1
            writer.writerow(row)
    return changed


#: Cabeçalho das planilhas atuais (18 colunas), como o portal o publica
#: (``remuneracao_2026-04``). Usado quando o membro vem **sem** cabeçalho.
CABECALHO_ATUAL = (
    "NOME",
    "CARGO",
    "ORGÃO",
    "REMUNERAÇÃO",
    "FÉRIAS/13º",
    "PAGAMENTOS EVENTUAIS",
    "LICENÇA PRÊMIO",
    "ABONO PERMANÊNCIA",
    "REDUTOR",
    "RENDIMENTO LÍQUIDO",
    "GRUPO",
    "SITUAÇÃO FUNCIONAL",
    "REGIME DE CONTRATAÇÃO",
    "JORNADA DE TRABALHO",
    "REFERENCIA",
    "GRAU",
    "DATA DE INGRESSO",
    "DATA DE NOMEAÇÃO NO CARGO",
)
# valor de dado, que nenhum nome de coluna tem: ``1.400,00`` ou ``16/06/2025``
_VALOR_DE_DADO = re.compile(r"\d{1,3}(\.\d{3})*,\d{2}|\d{2}/\d{2}/\d{4}")


def _first_row(csv_path: Path) -> list[str]:
    with open(csv_path, encoding="utf-8", newline="") as fh:
        return next(csv.reader(fh, delimiter=";"), [])


def _headerless_columns(csv_path: Path) -> list[str] | None:
    """Nomes das colunas quando o membro não tem cabeçalho; ``None`` se tem.

    Há meses (``remuneracao_2026-05``) em que o portal publica o CSV sem a linha
    de cabeçalho: a primeira linha já é um registro, com valores monetários e
    datas. Lida como cabeçalho, ela dava nome às colunas (``a_ucena_rosa...``,
    ``1_400_00``, ``''``). Com 18 campos vale o cabeçalho atual; em outra largura
    não há como adivinhar os nomes, e o membro dá erro.
    """
    first = _first_row(csv_path)
    if not any(_VALOR_DE_DADO.fullmatch(v.strip()) for v in first):
        return None
    if len(first) != len(CABECALHO_ATUAL):
        raise ValueError(
            f"CSV sem cabeçalho e com {len(first)} colunas (esperadas "
            f"{len(CABECALHO_ATUAL)}); nomes não inferíveis"
        )
    return list(CABECALHO_ATUAL)


def _member_frame(csv_path: Path) -> pl.LazyFrame | None:
    """Plano lazy (streaming) de um membro, ou ``None`` se só tiver cabeçalho.

    Tudo é lido como texto, com o cabeçalho cru da fonte, sem os espaços das pontas
    (texto em branco vira nulo). O contrato de colunas (:func:`contrato`) casa o
    cabeçalho de cada era com as colunas do lake, converte datas e valores em reais
    e completa com nulo o que a era não publica; esta função só entrega o texto.
    Sem linha de cabeçalho, a primeira linha é dado e os nomes são os atuais.
    """
    sem_cabecalho = _headerless_columns(csv_path)
    if sem_cabecalho is None:
        lf = pl.scan_csv(csv_path, separator=";", infer_schema=False, encoding="utf8")
        if lf.head(1).collect().height == 0:
            return None
    else:
        lf = pl.scan_csv(
            csv_path,
            separator=";",
            infer_schema=False,
            encoding="utf8",
            has_header=False,
            new_columns=sem_cabecalho,
        )
    # ``ano`` e ``mes`` são só a partição (``partitions=`` do ``write_polars``): como
    # coluna eles seriam descartados na gravação, depois de uma segunda avaliação do
    # plano inteiro só para conferir que valem o da partição.
    return lf.with_columns(
        pl.when(pl.col(c).str.strip_chars().str.len_chars() == 0)
        .then(None)
        .otherwise(pl.col(c).str.strip_chars())
        .alias(c)
        for c in lf.collect_schema().names()
    )


def _csv_limpo(lf: pl.LazyFrame, dest: Path) -> bool:
    """Grava ``lf`` (texto aparado) em ``dest`` como CSV ``;`` com aspas só se preciso.

    O contrato lê o CSV pelo DuckDB, que não apara texto; o aparo é do conversor, e
    por isso o membro passa por aqui antes. Devolve se algum campo tem quebra de
    linha (entre aspas), caso em que o DuckDB só lê com uma thread.
    """
    colunas = lf.collect_schema().names()
    multilinha = bool(
        lf.select(
            pl.any_horizontal(pl.col(c).str.contains(r"[\r\n]") for c in colunas).any()
        )
        .collect()
        .item()
    )
    lf.sink_csv(dest, separator=";", quote_style="necessary", engine="streaming")
    return multilinha


def _write_member(
    writer: LakeWriter,
    csv_path: Path,
    raw_file: Path,
    partitions: dict[str, int],
    key: str,
    origin_outputs: list[str] | None = None,
    avisos: list[str] | None = None,
    label: str | None = None,
):
    """Escreve um membro; ``None`` se ele só tiver cabeçalho.

    O texto é aparado (:func:`_member_frame`) e o contrato tipa as colunas na escrita
    (DuckDB). Valor que não converte para o tipo, dentro da tolerância do contrato,
    vira nulo; a contagem por coluna vai para ``avisos`` (e não passa em silêncio).
    Acima da tolerância o motor falha com a coluna, a contagem e exemplos.
    """
    lf = _member_frame(csv_path)
    if lf is None:
        return None
    limpo = csv_path.with_name("membro-limpo.csv")
    multilinha = _csv_limpo(lf, limpo)
    written = writer.write_duckdb(
        limpo,
        src_origin=raw_file,
        partitions=partitions,
        file_key_name=key,
        separator=";",
        encoding="utf-8",
        header=True,
        quote='"',
        escape='"',
        parallel=not multilinha,
        contract=contrato("remuneracao"),
        converter=f"transparencia-sp-fetcher {__version__}",
        origin_outputs=origin_outputs,
    )
    limpo.unlink(missing_ok=True)
    if written.cast_nulls:
        detalhe = ", ".join(f"{c}: {n}" for c, n in sorted(written.cast_nulls.items()))
        texto = (
            f"{label or raw_file.name} em {raw_file.name}: valor que não converte "
            f"para o tipo da coluna ficou nulo ({detalhe})"
        )
        logger.warning("transparencia-sp: %s", texto)
        if avisos is not None:
            avisos.append(texto)
    return written


#: Um membro só com cabeçalho é pequeno; acima disso nem se confere.
_PRESCAN_BYTES = 64 * 1024


def _only_header(raw_file: Path, kind: str, name: str | None) -> bool:
    """Se o membro só tem cabeçalho (não gera Parquet), como :func:`_write_member`.

    Só um membro pequeno é conferido, com a mesma leitura da gravação
    (:func:`_member_frame`); um grande, ilegível ou duvidoso conta como dado, o
    que só custa reabrir o arquivo no build seguinte. Serve para a lista de
    saídas do arquivo, que não pode ter um membro que nunca é gravado.
    """
    parts: list[bytes] = []
    seen = 0
    chunks = _member_chunks(raw_file, kind, name)
    try:
        for chunk in chunks:
            seen += len(chunk)
            if seen > _PRESCAN_BYTES:
                return False
            parts.append(chunk)
    except Exception:
        return False
    finally:
        chunks.close()
    try:
        with _member_as_utf8(raw_file, kind, name, b"".join(parts)) as csv_path:
            return _member_frame(csv_path) is None
    except Exception:
        return False


#: Sufixos que o conversor abre (contêiner RAR/ZIP ou CSV/TXT solto).
_DATA_SUFFIXES = (".rar", ".zip", ".csv", ".txt")


def _arquivos_brutos(input_path: Path) -> list[Path]:
    return [
        f
        for f in sorted(input_path.rglob("*"))
        if f.is_file() and not f.name.endswith((".manifest.json", ".tmp"))
    ]


def _novo_writer(
    dataset_dir: Path,
    descriptor: DatasetDescriptor,
    dataset: str,
    *,
    force: bool = False,
) -> LakeWriter:
    """``LakeWriter`` do dataset, com a revisão do conversor dele (se houver)."""
    return LakeWriter(
        dataset_dir,
        descriptor,
        force=force,
        converter_revision=REVISAO_DO_CONVERSOR.get(dataset),
        if_converter_older=True,
    )


#: Formato que vale quando o contêiner traz o mesmo arquivo em mais de um.
_PREFERENCIA_DE_MEMBRO = (".csv", ".txt")


def _crc_do_membro(path: Path, kind: str, name: str) -> int | None:
    """CRC-32 que o ZIP guarda do membro (sem ler o conteúdo); ``None`` fora do ZIP."""
    if kind != "zip":
        return None
    with zipfile.ZipFile(path) as zf:
        return zf.getinfo(name).CRC


def _membros_distintos(
    path: Path, kind: str, names: list[str | None]
) -> tuple[list[str | None], list[tuple[str, bool]]]:
    """Tira do contêiner o membro que repete outro com outra extensão.

    O portal grava ``Remuneracao.csv`` e ``Remuneracao.txt`` no mesmo ZIP (idênticos
    byte a byte, ou, em 2026-05, o ``.txt`` com um cabeçalho de onze colunas sobre
    linhas de dezoito). Os dois dariam a mesma chave de saída; vale o ``.csv`` (ou o
    primeiro formato de ``_PREFERENCIA_DE_MEMBRO``) e o outro não é lido. Devolve os
    membros a ler e, de cada membro ignorado, o texto do aviso e se o conteúdo
    difere (pelo CRC-32 que o ZIP guarda; só o ZIP o mostra).
    """
    grupos: dict[str, list[str]] = {}
    for name in names:
        if name is not None:
            stem = str(PurePosixPath(name).with_suffix("")).lower()
            grupos.setdefault(stem, []).append(name)
    ignorados: dict[str, str] = {}
    for membros in grupos.values():
        if len(membros) < 2:
            continue
        ordem = sorted(
            membros,
            key=lambda n: (
                _PREFERENCIA_DE_MEMBRO.index(PurePosixPath(n).suffix.lower())
                if PurePosixPath(n).suffix.lower() in _PREFERENCIA_DE_MEMBRO
                else len(_PREFERENCIA_DE_MEMBRO),
                n,
            ),
        )
        for repetido in ordem[1:]:
            ignorados[repetido] = ordem[0]
    avisos: list[tuple[str, bool]] = []
    for repetido, mantido in ignorados.items():
        igual = _crc_do_membro(path, kind, repetido) == _crc_do_membro(
            path, kind, mantido
        )
        texto = f"{path.name}: {repetido} repete {mantido} e não foi lido"
        if not igual:
            texto += f" (o conteúdo difere; vale {mantido})"
        avisos.append((texto, not igual))
    return [n for n in names if n not in ignorados], avisos


class _ConteudoDeOutroMes(Exception):
    """O contêiner foi gravado antes do mês que o nome dele diz."""


def _data_do_conteudo(path: Path, kind: str) -> date | None:
    """Data do membro de dados mais novo, ou ``None`` se o contêiner não a diz."""
    datas: list[date] = []
    if kind == "zip":
        with zipfile.ZipFile(path) as zf:
            datas = [
                date(*i.date_time[:3])
                for i in zf.infolist()
                # 1980-01-01 é o zero do formato: membro sem data
                if _is_data_member(i.filename) and i.date_time[0] > 1980
            ]
    elif kind == "rar":
        backend, tool = _rar_backend()
        if backend == "7z":
            for fields in _sevenzip_entries(str(tool), path):
                modified = fields.get("Modified", "")[:10]
                if _is_data_member(fields["Path"]) and modified:
                    datas.append(date.fromisoformat(modified))
        else:
            with tool.file_reader(str(path)) as archive:  # type: ignore[attr-defined]
                datas = [
                    datetime.fromtimestamp(e.mtime).date()
                    for e in archive
                    if _is_data_member(e.pathname) and e.mtime
                ]
    return max(datas, default=None)


def _conferir_mes(path: Path, kind: str, ano: int, mes: int) -> None:
    """Recusa o contêiner cujo conteúdo é anterior ao mês do nome.

    A folha de um mês só existe depois de ele começar. O portal já publicou, com o
    nome de 2018-03, o arquivo de 2017-03 (membro de 2017-04-13); pela data do membro
    dá para saber sem comparar conteúdos.
    """
    try:
        data = _data_do_conteudo(path, kind)
    except RarUnavailableError:
        raise
    except Exception as exc:  # data ilegível não condena o arquivo
        logger.info("transparencia-sp: %s: data do conteúdo: %s", path.name, exc)
        return
    if data is not None and data < date(ano, mes, 1):
        raise _ConteudoDeOutroMes(
            f"{path.name}: o conteúdo é de {data.isoformat()}, anterior ao mês "
            f"{ano}-{mes:02d}, e não foi gravado"
        )


def _versao_anterior(
    raw_file: Path, arquivos: Iterable[Path], recusados: Collection[Path]
) -> Path | None:
    """A versão mais nova do mesmo bruto fora ``recusados``, ou ``None``."""
    chave = file_key(raw_file.name)
    outras = [
        f
        for f in arquivos
        if f.parent == raw_file.parent
        and f not in recusados
        and file_key(f.name) == chave
    ]
    return next(iter(select_current(outras)), None)


def _versao_boa(raw_file: Path, arquivos: Sequence[Path]) -> Path | None:
    """A versão do bruto que o conversor grava; ``None`` se nenhuma serve.

    Só abre o contêiner se houver outra versão para pôr no lugar.
    """
    period = _extract_year_month(raw_file.name)
    recusados: set[Path] = set()
    atual: Path | None = raw_file
    if period is None or _versao_anterior(raw_file, arquivos, {raw_file}) is None:
        return raw_file
    while atual is not None:
        try:
            _conferir_mes(atual, _container_kind(atual), *period)
        except _ConteudoDeOutroMes:
            recusados.add(atual)
            atual = _versao_anterior(atual, arquivos, recusados)
        except RarUnavailableError:
            return atual
        else:
            return atual
    return None


_SERIE_HISTORICO = PASTAS["historico"]
_SERIE_RAR = PASTAS["rar"]


def _serie(relative: Path) -> str | None:
    """Pasta-parte do bruto (nome novo), ou ``None`` fora das pastas da fonte."""
    if len(relative.parts) < 2:
        return None
    pasta = relative.parts[0]
    return PASTAS.get(pasta, pasta if pasta in _PASTAS_NOVAS else None)


_CONSOLIDADO = "remuneracao"
_GRUPOS = frozenset(
    {"remuneracaoaposentados", "remuneracaoativos", "remuneracaopensionistas"}
)


def _linhas_de_dados(path: Path, kind: str, name: str) -> int:
    """Linhas do membro, sem contar o cabeçalho (se houver)."""
    linhas = 0
    primeira = b""
    ultimo = b"\n"
    for chunk in _member_chunks(path, kind, name):
        if not linhas:
            primeira += chunk.partition(b"\n")[0]
        linhas += chunk.count(b"\n")
        ultimo = chunk[-1:] or ultimo
    linhas += ultimo != b"\n"
    campos = primeira.decode("latin-1").strip().split(";")
    tem_cabecalho = not any(_VALOR_DE_DADO.fullmatch(c.strip(' "')) for c in campos)
    return linhas - tem_cabecalho


def _sem_grupos_repetidos(
    path: Path, kind: str, names: list[str | None]
) -> tuple[list[str | None], str | None]:
    """Tira os arquivos por grupo que o consolidado do mesmo contêiner já traz.

    Desde 2026-05 o ZIP traz ``Remuneracao`` e, além dele, as mesmas linhas divididas
    em ``RemuneracaoAposentados``, ``...Ativos`` e ``...Pensionistas``. Vale o
    consolidado, e só se a soma das linhas dos três for a dele; se não for, todos
    ficam e o segundo valor é o aviso.
    """
    por_nome = {PurePosixPath(n).stem.lower(): n for n in names if n is not None}
    if _CONSOLIDADO not in por_nome or not _GRUPOS <= por_nome.keys():
        return names, None
    total = _linhas_de_dados(path, kind, por_nome[_CONSOLIDADO])
    soma = sum(_linhas_de_dados(path, kind, por_nome[g]) for g in _GRUPOS)
    if total != soma:
        return names, (
            f"{path.name}: {por_nome[_CONSOLIDADO]} tem {total} linhas e os arquivos "
            f"por grupo somam {soma}; todos foram gravados"
        )
    grupos = {por_nome[g] for g in _GRUPOS}
    return [n for n in names if n not in grupos], None


def _apagar_saidas(
    writer: LakeWriter,
    partitions: dict[str, int],
    raw_file: Path,
    *,
    manter: Collection[str] = (),
    so_esta_versao: bool = False,
) -> list[str]:
    """Apaga da partição os Parquets de ``raw_file`` que o conversor não grava mais.

    Só sai Parquet deste dataset cuja origem é o mesmo bruto (qualquer versão dele, ou
    só esta) e cuja chave não está em ``manter``. Devolve os nomes apagados.
    """
    descriptor = writer.descriptor
    pasta = partition_dir(writer.dataset_dir, partitions)
    apagados: list[str] = []
    with dataset_lock(writer.dataset_dir):
        for path in sorted(pasta.glob("*.parquet")):
            try:
                with pq.ParquetFile(path) as parquet:
                    footer = footer_from_metadata(parquet.metadata)
            except (OSError, ArrowException):
                continue
            origem = footer.get("quantilica.origin_file", "")
            mesma = (
                origem == raw_file.name
                if so_esta_versao
                else file_key(origem) == file_key(raw_file.name)
            )
            if (
                not mesma
                or footer.get("quantilica.source_id") != descriptor.source_id
                or footer.get("quantilica.dataset_id") != descriptor.dataset_id
                or footer.get(META_FILE_KEY) in manter
            ):
                continue
            path.unlink()
            apagados.append(path.name)
    return apagados


class TransparenciaSpLakeConverter:
    """Converts SP public servant payroll data into Universal Hive Parquet Lake."""

    def __init__(self, source_id: str = SOURCE_ID) -> None:
        self.source_id = source_id

    def datasets(self) -> list[str]:
        """Return available dataset identifiers."""
        return list(DATASETS)

    def inventory(self, input_dir: Path) -> list[Planned]:
        """O que o conversor faz com cada bruto, para a cobertura da auditoria.

        - Os contêineres e CSVs mensais vigentes (``rar``, ``historico``,
          ``corrente``) alimentam o dataset ``remuneracao`` e devem gerar Parquet.
        - O dicionário de dados (XLSX) e qualquer arquivo que o conversor não abre
          são ``nao_tabular``.
        - Versão anterior de um bruto que tem outra mais nova é ``superado``.
        - ``derivados/remuneracao_AAAA-MM@...parquet`` são o mesmo mês já em Parquet
          (acervo da coleta antiga). O conversor lê o contêiner do mesmo mês, não
          o Parquet: com o contêiner vigente do mês no bruto o derivado é ``gemeo``
          (o lake vale pela versão vigente do contêiner; o derivado fica como acervo).
          Sem ele, o derivado fica esperando Parquet que ninguém gera, e a
          auditoria o acusa: nunca se esconde um mês que só existe como derivado.
        - RAR de um mês que tem o ZIP do histórico é ``gemeo``: vale o histórico.
        - Contêiner com conteúdo anterior ao mês do nome é ``gemeo`` quando há uma
          versão anterior boa, que passa a ser a esperada. Sem ela, continua
          esperando Parquet, e a auditoria acusa o mês que falta.
        """
        input_path = Path(input_dir)
        if not input_path.is_dir():
            return []
        arquivos = _arquivos_brutos(input_path)
        novos = nomes_novos_presentes(f.relative_to(input_path) for f in arquivos)
        vigentes = set(select_current(arquivos))
        de_outro_mes: set[Path] = set()
        for f in sorted(vigentes):
            boa = _versao_boa(f, arquivos)
            if boa is not None and boa != f:
                vigentes.add(boa)
                de_outro_mes.add(f)
        vigentes -= de_outro_mes
        meses_do_historico = {
            _extract_year_month(f.name)
            for f in vigentes
            if _serie(f.relative_to(input_path)) == _SERIE_HISTORICO
            and f.suffix.lower() in _DATA_SUFFIXES
        }
        meses_com_conteiner = {
            period
            for f in vigentes
            if f.suffix.lower() in _DATA_SUFFIXES
            and not _e_auxiliar(f.relative_to(input_path))
            and not superado_por_nome_novo(f.relative_to(input_path), novos)
            and (period := _extract_year_month(f.name)) is not None
        }
        planned: list[Planned] = []
        for f in arquivos:
            rel = f.relative_to(input_path)
            suffix = f.suffix.lower()
            if _e_auxiliar(rel):
                planned.append(Planned(f, skip_reason="nao_tabular"))
            elif f in de_outro_mes:
                planned.append(Planned(f, skip_reason="gemeo"))
            elif superado_por_nome_novo(rel, novos) or f not in vigentes:
                planned.append(Planned(f, skip_reason="superado"))
            elif (
                _serie(rel) == _SERIE_RAR
                and _extract_year_month(f.name) in meses_do_historico
            ):
                planned.append(Planned(f, skip_reason="gemeo"))
            elif suffix == ".parquet" and _derivado_de_mes_convertido(
                f, meses_com_conteiner
            ):
                planned.append(Planned(f, skip_reason="gemeo"))
            elif suffix == ".parquet" or suffix in _DATA_SUFFIXES:
                planned.append(Planned(f, dataset="remuneracao"))
            else:
                planned.append(Planned(f, skip_reason="nao_tabular"))
        return planned

    def convert(
        self,
        input_dir: Path,
        lake_dir: Path,
        *,
        datasets: Sequence[str] | None = None,
        force: bool = False,
    ) -> ConvertResult:
        res = ConvertResult()
        input_path = Path(input_dir)
        lake_path = Path(lake_dir)

        if not input_path.exists():
            return res

        target_datasets = set(datasets or DATASETS)
        if "remuneracao" not in target_datasets:
            return res

        # Initialize LakeWriter for remuneracao
        descriptor = DatasetDescriptor(
            source_id=self.source_id,
            dataset_id="remuneracao",
            alias="remuneracao",
            partition_keys=["ano", "mes"],
            partition_types=partition_types_for(["ano", "mes"]),
            schema_version=SCHEMA_VERSION,
        )
        writer = _novo_writer(
            lake_path / self.source_id / "remuneracao",
            descriptor,
            "remuneracao",
            force=force,
        )

        # Gather active raw files
        all_raw_files = _arquivos_brutos(input_path)
        novos = nomes_novos_presentes(f.relative_to(input_path) for f in all_raw_files)
        active_files = select_current(all_raw_files)

        a_converter: list[tuple[Path, str | None, tuple[int, int]]] = []
        for raw_file in active_files:
            rel = raw_file.relative_to(input_path)
            if _e_auxiliar(rel):
                logger.info("transparencia-sp: %s e auxiliar; nao convertido", raw_file)
                res.skipped += 1
                continue
            if superado_por_nome_novo(rel, novos):
                res.skipped += 1
                continue
            period = _extract_year_month(raw_file.name)
            if period is None:
                res.errors.append(
                    f"{raw_file.name}: período (ano/mês) não inferível do nome "
                    "nem do carimbo; arquivo não convertido"
                )
                continue
            a_converter.append((raw_file, _serie(rel), period))

        # O histórico vem antes: o RAR do mesmo mês só fica de fora com ele em dia.
        a_converter.sort(key=lambda item: item[1] != _SERIE_HISTORICO)
        historico_em_dia: set[tuple[int, int]] = set()
        for raw_file, serie, period in a_converter:
            partitions: dict[str, int] = {"ano": period[0], "mes": period[1]}
            if serie == _SERIE_RAR and period in historico_em_dia:
                res.skipped += 1
                for nome in _apagar_saidas(writer, partitions, raw_file):
                    res.warnings.append(
                        f"{nome}: removido; o mês vem do ZIP do histórico"
                    )
                continue
            em_dia = self._converter_mes(
                writer, raw_file, partitions, all_raw_files, res
            )
            if em_dia and serie == _SERIE_HISTORICO:
                historico_em_dia.add(period)

        return res

    def _converter_mes(
        self,
        writer: LakeWriter,
        raw_file: Path,
        partitions: dict[str, int],
        arquivos: Sequence[Path],
        res: ConvertResult,
    ) -> bool:
        """Converte o bruto vigente do mês; se for de outro mês, a versão anterior.

        Devolve se o mês ficou em dia: ao menos uma saída e nenhum erro.
        """
        recusados: set[Path] = set()
        atual: Path | None = raw_file
        while atual is not None:
            erros = len(res.errors)
            try:
                saidas = self._converter_arquivo(writer, atual, partitions, res)
            except _ConteudoDeOutroMes as exc:
                logger.warning("transparencia-sp: %s", exc)
                res.warnings.append(str(exc))
                for nome in _apagar_saidas(
                    writer, partitions, atual, so_esta_versao=True
                ):
                    res.warnings.append(f"{nome}: removido; conteúdo de outro mês")
                recusados.add(atual)
                atual = _versao_anterior(atual, arquivos, recusados)
                continue
            return saidas > 0 and len(res.errors) == erros
        return False

    def _converter_arquivo(
        self,
        writer: LakeWriter,
        raw_file: Path,
        partitions: dict[str, int],
        res: ConvertResult,
    ) -> int:
        """Converte os membros de um bruto; devolve quantas saídas ele tem.

        Raises:
            _ConteudoDeOutroMes: O conteúdo é anterior ao mês do nome.
        """
        try:
            # Decisão de pular antes de qualquer acesso ao bruto (o bruto pode
            # estar em disco de rede lento): só o sidecar e os rodapés do lake.
            # Os membros de um contêiner só são conhecidos depois de aberto;
            # cada Parquet declara a lista de saídas do arquivo
            # (origin_outputs) e o pulo exige que todas existam, de modo que
            # uma conversão interrompida ou um membro que falha reabre o arquivo.
            versao = contrato("remuneracao").version
            if writer.origin_complete(raw_file, contract_version=versao):
                saidas = len(
                    writer.origin_outputs(raw_file, contract_version=versao) or ()
                )
                res.skipped += saidas or 1
                return saidas or 1
            kind = _container_kind(raw_file)
            members = _member_names(raw_file, kind)
            _conferir_mes(raw_file, kind, partitions["ano"], partitions["mes"])
        except _ConteudoDeOutroMes:
            raise
        except RarUnavailableError as exc:
            res.errors.append(f"{raw_file.name}: {exc}")
            return 0
        except Exception as exc:
            res.errors.append(f"{raw_file.name}: arquivo ilegível: {exc}")
            return 0

        members, repetidos = _membros_distintos(raw_file, kind, members)
        for aviso, difere in repetidos:
            if difere:
                logger.warning("transparencia-sp: %s", aviso)
                res.warnings.append(aviso)
            else:
                logger.info("transparencia-sp: %s", aviso)
        try:
            members, aviso_grupos = _sem_grupos_repetidos(raw_file, kind, members)
        except Exception as exc:
            res.errors.append(f"{raw_file.name}: arquivo ilegível: {exc}")
            return 0
        if aviso_grupos:
            logger.warning("transparencia-sp: %s", aviso_grupos)
            res.warnings.append(aviso_grupos)

        # Todas as saídas do arquivo, antes da primeira gravação. Um membro que
        # falha fica na lista e nunca é gravado: o arquivo é reaberto a cada
        # build e o erro volta, como sem o pulo. O que só tem cabeçalho nunca
        # dá saída e é erro de ninguém: fora da lista.
        outputs = [
            output_id(partitions, composite_file_key(raw_file, name).lower())
            for name in members
            if not _only_header(raw_file, kind, name)
        ]
        chaves = {composite_file_key(raw_file, name).lower() for name in members}
        erros = len(res.errors)
        for name in members:
            label = name or raw_file.name
            # Um arquivo de origem por membro: chave composta arquivo+membro.
            # Só com a chave do arquivo, o LakeWriter tomaria os membros
            # seguintes por já convertidos (mesmo sha256 e partição).
            key = composite_file_key(raw_file, name).lower()
            try:
                if writer.is_current(
                    raw_file,
                    partitions=partitions,
                    file_key_name=key,
                    origin_outputs=outputs,
                    contract=contrato("remuneracao"),
                ):
                    res.skipped += 1
                    continue
                with _member_as_utf8(raw_file, kind, name) as csv_path:
                    try:
                        written = _write_member(
                            writer,
                            csv_path,
                            raw_file,
                            partitions,
                            key,
                            outputs,
                            res.warnings,
                            label,
                        )
                    except Exception as exc:
                        if not _is_ragged_error(exc):
                            raise
                        fixed = csv_path.with_name("membro-reparado.csv")
                        changed = repair_ragged_csv(csv_path, fixed)
                        logger.warning(
                            "transparencia-sp: %s: %d linha(s) com campos a mais; "
                            "excedente unido a ultima coluna",
                            label,
                            changed,
                        )
                        written = _write_member(
                            writer,
                            fixed,
                            raw_file,
                            partitions,
                            key,
                            outputs,
                            res.warnings,
                            label,
                        )
                    if written is None:
                        continue
                if written.status == "skipped":
                    res.skipped += 1
                else:
                    res.converted += 1
            except Exception as exc:
                res.errors.append(
                    f"Erro ao converter {label} em {raw_file.name}: "
                    f"{one_line(exc, ERROR_LIMIT)}"
                )
        if outputs and len(res.errors) == erros:
            for nome in _apagar_saidas(writer, partitions, raw_file, manter=chaves):
                res.warnings.append(
                    f"{nome}: removido; {raw_file.name} não o grava mais"
                )
        return len(outputs)


converter = TransparenciaSpLakeConverter()
