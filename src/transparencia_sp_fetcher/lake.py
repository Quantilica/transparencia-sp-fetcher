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
import unicodedata
import zipfile
from collections.abc import Generator, Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

try:
    import polars as pl
    from quantilica.analytics.lake import ConvertResult, LakeWriter, output_id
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


def _member_frame(csv_path: Path, partitions: dict[str, int]) -> pl.LazyFrame | None:
    """Plano lazy (streaming) de um membro, ou ``None`` se só tiver cabeçalho.

    Tudo é lido como texto; só as colunas monetárias viram ``Float64`` (``1.400,50``).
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
    names = {c: _norm_col(c) for c in lf.collect_schema().names()}
    lf = lf.rename(names)
    for col in (n for n in names.values() if _is_monetary(n)):
        lf = lf.with_columns(
            pl.col(col)
            .str.replace_all(r"\.", "")
            .str.replace(",", ".", literal=True)
            .cast(pl.Float64, strict=False)
            .alias(col)
        )
    return lf.with_columns(
        pl.lit(partitions["ano"]).cast(pl.Int32).alias("ano"),
        pl.lit(partitions["mes"]).cast(pl.Int32).alias("mes"),
    )


def _write_member(
    writer: LakeWriter,
    csv_path: Path,
    raw_file: Path,
    partitions: dict[str, int],
    key: str,
    origin_outputs: list[str] | None = None,
):
    """Escreve um membro; ``None`` se ele só tiver cabeçalho."""
    lf = _member_frame(csv_path, partitions)
    if lf is None:
        return None
    return writer.write_polars(
        lf,
        src=raw_file,
        partitions=partitions,
        file_key_name=key,
        origin_outputs=origin_outputs,
    )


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
            return _member_frame(csv_path, {"ano": 0, "mes": 0}) is None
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
        writer = LakeWriter(
            lake_path / self.source_id / "remuneracao", descriptor, force=force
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
                                writer, csv_path, raw_file, partitions, key, outputs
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
                                writer, fixed, raw_file, partitions, key, outputs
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
