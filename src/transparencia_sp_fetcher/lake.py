"""Universal Hive Parquet Lake converter for transparencia-sp-fetcher."""

from __future__ import annotations

import codecs
import csv
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata
import zipfile
from collections.abc import Generator, Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Any

try:
    import polars as pl
    from quantilica.analytics.lake import ConvertResult, LakeWriter, output_id
    from quantilica.analytics.schema import EraSchemaResolver
    from quantilica.core.lake import (
        DatasetDescriptor,
        Planned,
        composite_file_key,
        partition_types_for,
        select_current,
    )
except ImportError as exc:
    raise ImportError(
        "transparencia_sp_fetcher.lake requer o extra 'analysis': "
        "uv add 'transparencia-sp-fetcher[analysis]' "
        "--index https://index.quantilica.com/simple/"
    ) from exc

logger = logging.getLogger(__name__)

SOURCE_ID = "transparencia-sp"
DATASETS = ["remuneracao"]

#: Revisão do que o conversor grava, por dataset: sobe quando a mudança não toca o
#: bruto, só o nome ou o tipo das colunas (ou o que vira saída). O ``LakeWriter``
#: grava a revisão em cada Parquet e, com ``if_converter_older``, reconverte sozinho
#: no build seguinte o que foi gravado com revisão menor (ausente vale 0), sem
#: ``--force``. Dataset fora do mapa não declara revisão e nada muda para ele.
#:
#: 1: colunas harmonizadas entre as eras da fonte (esquema canônico, ``ESQUEMA``),
#: texto sem espaços nas pontas e membro ``.txt`` repetido do ``.csv`` não lido.
#: Mudar de novo nome, tipo ou conjunto de colunas pede subir o valor aqui.
#:
#: Atenção: ``remuneracao`` tem cerca de 1 milhão de linhas por mês e 14 anos de
#: série; subir a revisão reconverte tudo no build seguinte, sem interruptor.
REVISAO_DO_CONVERSOR: dict[str, int] = {"remuneracao": 1}


def _norm_col(col_name: str) -> str:
    s = unicodedata.normalize("NFKD", col_name)
    s = s.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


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


def _sevenzip_list(exe: str, path: Path) -> list[str]:
    """Caminhos dos membros-arquivo (sem pastas) via ``7z l -slt -ba``."""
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
    names: list[str] = []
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
        names.append(fields["Path"])
    return names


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


_MONETARY_TERMS = (
    "remuneracao",
    "salario",
    "ferias",
    "pagamentos",
    "licenca",
    "abono",
    "redutor",
    "total_liquido",
    "liquido",
    "bruto",
    "descontos",
)


def _is_monetary(col: str) -> bool:
    # eras antigas: TOTDOMES/TOTBRUTO/TOTLIQ (2012) e TOT*_FINAL (2013-2016)
    return col.startswith("tot") or any(t in col for t in _MONETARY_TERMS)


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
    return [_norm_col(c) for c in CABECALHO_ATUAL]


#: Esquema canônico do dataset: as colunas que o conjunto das eras da fonte reúne,
#: com os nomes da era mais longa (2016-08 a 2025-06 e arquivo corrente). Todo
#: Parquet sai com todas elas, na ordem abaixo, e com ``null`` tipado no que a era
#: do arquivo não publica. Texto fica texto; só valor em reais é ``Float64``.
ESQUEMA: dict[str, Any] = {
    "nome": pl.String,
    "cpf": pl.String,
    "cargo": pl.String,
    "orgao": pl.String,
    "grupo": pl.String,
    "situacao_funcional": pl.String,
    "regime_de_contratacao": pl.String,
    "jornada_de_trabalho": pl.String,
    "referencia": pl.String,
    "grau": pl.String,
    "data_de_ingresso": pl.String,
    "data_de_nomeacao_no_cargo": pl.String,
    "remuneracao_do_mes": pl.Float64,
    "remuneracao_do_mes_com_abono_e_redutor": pl.Float64,
    "ferias_e_13o_salario": pl.Float64,
    "pagamentos_eventuais": pl.Float64,
    "licenca_premio_indenizada": pl.Float64,
    "abono_permanencia_outras_indenizacoes": pl.Float64,
    "redutor_salarial": pl.Float64,
    "total_bruto": pl.Float64,
    "total_liquido_r": pl.Float64,
}

#: Eras de cabeçalho da fonte: ``{coluna normalizada do arquivo: coluna do
#: esquema}``. A era de um arquivo é a que casa com mais colunas dele (as eras não
#: dividem coluna, salvo ``totliq_final``, que tem o mesmo destino nas duas); o
#: arquivo que já usa os nomes canônicos (2016-08 a 2025-06) não precisa de era.
#: A fonte não publica tabela de equivalência; ela vem do nome e dos valores por
#: pessoa entre meses vizinhos. ``TOTDOMES`` e ``TOTMES_FINAL`` (até 2016-05) **não**
#: são ``remuneracao_do_mes``: em 2016-05 x 2016-06, entre as pessoas com redutor,
#: 94,5% têm ``TOTMES_FINAL = TOT_REMUN + TOT_AB_PERM + TOT_REDUTOR``, e
#: ``TOT_REMUN`` (2016-06 em diante) é a remuneração do mês sem o abono e sem o
#: redutor (em 2016-07 x 2016-08 é igual a ``REMUNERAÇÃO DO MÊS`` para 92,9% das
#: pessoas com redutor). Eles vão para a coluna própria
#: ``remuneracao_do_mes_com_abono_e_redutor``, e ``remuneracao_do_mes`` fica nula
#: antes de 2016-06.
ERAS: dict[str, dict[str, str]] = {
    # 2012-06 a 2012-09 (RAR): seis colunas
    "2012-totais": {
        "totdomes": "remuneracao_do_mes_com_abono_e_redutor",
        "totbruto": "total_bruto",
        "totliq": "total_liquido_r",
    },
    # 2012-10 a 2016-05 (RAR): os mesmos três totais com sufixo ``_final``
    "2012-totais-final": {
        "totmes_final": "remuneracao_do_mes_com_abono_e_redutor",
        "totbru_final": "total_bruto",
        "totliq_final": "total_liquido_r",
    },
    # 2016-06 e 2016-07 (RAR): parcelas em cabeçalho abreviado, sem total bruto
    "2016-parcelas": {
        "tot_remun": "remuneracao_do_mes",
        "tot_feria13": "ferias_e_13o_salario",
        "tot_pgeven": "pagamentos_eventuais",
        "tot_lic_pre": "licenca_premio_indenizada",
        "tot_ab_perm": "abono_permanencia_outras_indenizacoes",
        "tot_redutor": "redutor_salarial",
        "totliq_final": "total_liquido_r",
    },
    # 2019-06 e 2019-09 a 2021-02 (RAR): a coluna ``SITUAÇÃO`` traz ATIVOS,
    # APOSENTADOS e PENSIONISTAS, os valores que ``GRUPO`` passa a trazer depois
    "2019-situacao": {"situacao": "grupo"},
    # 2025-07 em diante (ZIP): cabeçalhos renomeados
    "2025-cabecalho-novo": {
        "remuneracao": "remuneracao_do_mes",
        "ferias_13o": "ferias_e_13o_salario",
        "licenca_premio": "licenca_premio_indenizada",
        "abono_permanencia": "abono_permanencia_outras_indenizacoes",
        "redutor": "redutor_salarial",
        "rendimento_liquido": "total_liquido_r",
    },
    # Arquivo corrente: cabeçalhos próprios. ``SITUAÇÃO DE DESLIGAMENTO`` tem os
    # mesmos valores e a mesma distribuição de ``SITUAÇÃO FUNCIONAL``.
    "corrente": {
        "situacao_de_desligamento": "situacao_funcional",
        "jornada": "jornada_de_trabalho",
        "ingresso": "data_de_ingresso",
        "nomeacao": "data_de_nomeacao_no_cargo",
    },
}


def _era_do_arquivo(colunas: Iterable[str]) -> dict[str, str]:
    """Mapeamento da era que casa com mais colunas do arquivo (vazio se nenhuma).

    Um destino que o arquivo já tem como coluna não é sobrescrito: a coluna de
    origem fica como está (e sai como coluna extra), em vez de colidir.
    """
    cols = set(colunas)
    melhor: dict[str, str] = {}
    acertos = 0
    for mapa in ERAS.values():
        n = sum(1 for origem in mapa if origem in cols)
        if n > acertos:
            melhor, acertos = mapa, n
    return {o: d for o, d in melhor.items() if o in cols and d not in cols}


def _extra_dtype(nome: str) -> Any:
    """Tipo de uma coluna que nenhuma era conhece: valor em reais ou texto."""
    return pl.Float64 if _is_monetary(nome) else pl.String


#: O resolver avisa a cada lote, por coluna (centenas de linhas por arquivo). Aqui
#: o aviso é um só por arquivo, com o total (``_write_member``); o filtro cala o do
#: resolver só na thread que está dentro de ``_resolver_calado``.
_RESOLVER_LOG = "quantilica.analytics.schema"
_calado = threading.local()


class _SemAvisoPorLote(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not getattr(_calado, "ativo", False)


logging.getLogger(_RESOLVER_LOG).addFilter(_SemAvisoPorLote())


@contextmanager
def _resolver_calado() -> Iterator[None]:
    _calado.ativo = True
    try:
        yield
    finally:
        _calado.ativo = False


def _member_frame(
    csv_path: Path, perdas: dict[str, int] | None = None
) -> pl.LazyFrame | None:
    """Plano lazy (streaming) de um membro, ou ``None`` se só tiver cabeçalho.

    Tudo é lido como texto, sem espaços nas pontas (texto em branco vira nulo).
    As colunas da era do arquivo são levadas ao esquema canônico (``ESQUEMA``) pelo
    ``EraSchemaResolver``, que também completa com ``null`` tipado o que a era não
    publica e converte os valores em reais (``1.400,50``) para ``Float64``. Um valor
    que não converte vira nulo e é somado em ``perdas`` (por coluna). Colunas que
    nenhuma era conhece seguem com o nome normalizado (nada se descarta). Sem linha
    de cabeçalho, a primeira linha é dado e os nomes são os atuais.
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
    names = {c: _norm_col(c) for c in lf.collect_schema().names()}
    lf = lf.rename(names)
    colunas = list(names.values())

    mapa = _era_do_arquivo(colunas)
    destinos = {c: mapa.get(c, c) for c in colunas}
    extras = {d: _extra_dtype(d) for d in destinos.values() if d not in ESQUEMA}
    resolver = EraSchemaResolver({**ESQUEMA, **extras}, eras={"arquivo": mapa})
    reais = {c for c, d in destinos.items() if resolver.schema[d] == pl.Float64}

    exprs: list[pl.Expr] = []
    for col in colunas:
        txt = pl.col(col).str.strip_chars()
        if col in reais:
            # milhar com ponto e decimal com vírgula; o resolver faz o cast
            txt = txt.str.replace_all(r"\.", "").str.replace(",", ".", literal=True)
        exprs.append(
            pl.when(txt.str.len_chars() == 0).then(None).otherwise(txt).alias(col)
        )
    lf = lf.with_columns(exprs)

    def harmonizar(df: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
        # Um resolver por chamada: o motor chama esta função em lotes paralelos e o
        # ``cast_failures`` do resolver é zerado a cada ``resolve()``.
        local = EraSchemaResolver(resolver.schema, eras=resolver.eras)
        with _resolver_calado():
            out = local.resolve(df, "arquivo")
        ordem = [*ESQUEMA, *(c for c in out.columns if c not in ESQUEMA)]
        return out.select(ordem), dict(local.cast_failures)

    schema = harmonizar(lf.head(0).collect())[0].schema
    soma = threading.Lock()

    def por_lote(df: pl.DataFrame) -> pl.DataFrame:
        out, falhas = harmonizar(df)
        if perdas is not None and falhas:
            with soma:
                for coluna, n in falhas.items():
                    perdas[coluna] = perdas.get(coluna, 0) + n
        return out

    # Sem pushdown: o resolver renomeia e cria colunas, e o otimizador (polars 1.x)
    # poda da entrada as que não aparecem pelo nome no esquema de saída.
    lf = lf.map_batches(
        por_lote,
        schema=schema,
        streamable=True,
        predicate_pushdown=False,
        projection_pushdown=False,
        slice_pushdown=False,
    )
    # ``ano`` e ``mes`` são só a partição (``partitions=`` do ``write_polars``): como
    # coluna eles seriam descartados na gravação, depois de uma segunda avaliação do
    # plano inteiro só para conferir que valem o da partição.
    return lf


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

    Valor em reais que não converte vira nulo; a contagem por coluna vai para
    ``avisos`` (e não passa em silêncio).
    """
    perdas: dict[str, int] = {}
    lf = _member_frame(csv_path, perdas)
    if lf is None:
        return None
    written = writer.write_polars(
        lf,
        src=raw_file,
        partitions=partitions,
        file_key_name=key,
        origin_outputs=origin_outputs,
    )
    if perdas:
        detalhe = ", ".join(f"{c}: {n}" for c, n in sorted(perdas.items()))
        texto = (
            f"{label or raw_file.name} em {raw_file.name}: valor que não é número "
            f"ficou nulo ({detalhe})"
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
        """
        input_path = Path(input_dir)
        if not input_path.is_dir():
            return []
        arquivos = _arquivos_brutos(input_path)
        vigentes = set(select_current(arquivos))
        meses_com_conteiner = {
            period
            for f in vigentes
            if f.suffix.lower() in _DATA_SUFFIXES
            and not _is_auxiliary(f.name)
            and (period := _extract_year_month(f.name)) is not None
        }
        planned: list[Planned] = []
        for f in arquivos:
            suffix = f.suffix.lower()
            if _is_auxiliary(f.name):
                planned.append(Planned(f, skip_reason="nao_tabular"))
            elif f not in vigentes:
                planned.append(Planned(f, skip_reason="superado"))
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
        )
        writer = _novo_writer(
            lake_path / self.source_id / "remuneracao",
            descriptor,
            "remuneracao",
            force=force,
        )

        # Gather active raw files
        all_raw_files = [f for f in input_path.rglob("*") if f.is_file()]
        active_files = select_current(all_raw_files)

        for raw_file in active_files:
            if _is_auxiliary(raw_file.name):
                logger.info("transparencia-sp: %s e auxiliar; nao convertido", raw_file)
                res.skipped += 1
                continue
            period = _extract_year_month(raw_file.name)
            if period is None:
                res.errors.append(
                    f"{raw_file.name}: período (ano/mês) não inferível do nome "
                    "nem do carimbo; arquivo não convertido"
                )
                continue
            ano, mes = period
            partitions = {"ano": ano, "mes": mes}

            # Sidecar de manifesto não é dado (não tem membros): nem abri-lo.
            if raw_file.name.endswith(".manifest.json"):
                continue

            try:
                # Decisão de pular antes de qualquer acesso ao bruto (o bruto pode
                # estar em disco de rede lento): só o sidecar e os rodapés do lake.
                # Os membros de um contêiner só são conhecidos depois de aberto;
                # cada Parquet declara a lista de saídas do arquivo
                # (origin_outputs) e o pulo exige que todas existam, de modo que
                # uma conversão interrompida ou um membro que falha reabre o arquivo.
                if writer.origin_complete(raw_file):
                    res.skipped += len(writer.origin_outputs(raw_file) or ()) or 1
                    continue
                kind = _container_kind(raw_file)
                members = _member_names(raw_file, kind)
            except RarUnavailableError as exc:
                res.errors.append(f"{raw_file.name}: {exc}")
                continue
            except Exception as exc:
                res.errors.append(f"{raw_file.name}: arquivo ilegível: {exc}")
                continue

            members, repetidos = _membros_distintos(raw_file, kind, members)
            for aviso, difere in repetidos:
                if difere:
                    logger.warning("transparencia-sp: %s", aviso)
                    res.warnings.append(aviso)
                else:
                    logger.info("transparencia-sp: %s", aviso)

            # Todas as saídas do arquivo, antes da primeira gravação. Um membro que
            # falha fica na lista e nunca é gravado: o arquivo é reaberto a cada
            # build e o erro volta, como sem o pulo. O que só tem cabeçalho nunca
            # dá saída e é erro de ninguém: fora da lista.
            outputs = [
                output_id(partitions, composite_file_key(raw_file, name).lower())
                for name in members
                if not _only_header(raw_file, kind, name)
            ]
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
                        f"Erro ao converter {label} em {raw_file.name}: {exc}"
                    )

        return res


converter = TransparenciaSpLakeConverter()
