"""O mínimo de um PDF que a Mira precisa saber antes de mandar para a IA, sem biblioteca de PDF: se tem senha (a IA
não lê PDF com senha) e quantas páginas tem (notas de até DOCUMENT_MAX_PAGES, para o custo ter teto).

A contagem procura a árvore de páginas (`/Type /Pages` com `/Count`), também dentro dos fluxos de objetos
comprimidos (`/ObjStm`, FlateDecode), com teto de descompressão contra arquivo-bomba. Quando não acha, devolve None:
quem chama segue só com o limite de tamanho do arquivo. Tudo em varredura linear (nada de expressão que volte atrás
num arquivo hostil).
"""

import bisect
import re
import zlib
from dataclasses import dataclass

MAX_INFLATED = 20_000_000  # bytes descomprimidos no total, somando todos os fluxos de objetos
_OBJECT_START = re.compile(rb"\d{1,10}\s+\d{1,5}\s+obj\b")
_PAGES = re.compile(rb"/Type\s*/Pages\b")
_PAGE = re.compile(rb"/Type\s*/Page\b(?!s)")
_COUNT = re.compile(rb"/Count\s+(\d{1,6})\b")
_OBJSTM = re.compile(rb"/Type\s*/ObjStm\b")


@dataclass(frozen=True)
class PdfInfo:
    pages: int | None  # None: não deu para saber
    encrypted: bool


def _stream_data_start(data: bytes, keyword: int) -> int | None:
    """Onde começam os dados de um fluxo cuja palavra `stream` está em `keyword` (depois do fim de linha)."""
    position = keyword + len(b"stream")
    if data[position : position + 2] == b"\r\n":
        return position + 2
    if data[position : position + 1] in (b"\n", b"\r"):
        return position + 1
    return None


def _streams(data: bytes) -> list[tuple[int, int, int]]:
    """(onde a palavra `stream` está, início dos dados, fim dos dados) de cada fluxo, numa passada só."""
    found = []
    cursor = 0
    while (keyword := data.find(b"stream", cursor)) >= 0:
        if keyword >= 3 and data[keyword - 3 : keyword] == b"end":  # o "endstream" de um fluxo anterior
            cursor = keyword + 6
            continue
        start = _stream_data_start(data, keyword)
        if start is None:
            cursor = keyword + 6
            continue
        end = data.find(b"endstream", start)
        if end < 0:
            break
        found.append((keyword, start, end))
        cursor = end + len(b"endstream")
    return found


def _skeleton(data: bytes, streams: list[tuple[int, int, int]]) -> bytes:
    """O PDF sem o conteúdo dos fluxos (páginas, imagens, fontes): só os dicionários dos objetos."""
    parts, cursor = [], 0
    for _, start, end in streams:
        parts.append(data[cursor:start])
        cursor = end
    parts.append(data[cursor:])
    return b"".join(parts)


def _object_bodies(skeleton: bytes) -> list[bytes]:
    ends = [match.start() for match in re.finditer(rb"\bendobj\b", skeleton)]
    bodies = []
    for match in _OBJECT_START.finditer(skeleton):
        index = bisect.bisect_left(ends, match.end())
        if index < len(ends):
            bodies.append(skeleton[match.end() : ends[index]])
    return bodies


def _counts_in(chunks: list[bytes]) -> list[int]:
    counts = []
    for chunk in chunks:
        for match in _PAGES.finditer(chunk):
            # O /Count da árvore fica no mesmo dicionário: logo antes ou logo depois do /Type /Pages.
            window = chunk[max(0, match.start() - 200) : match.end() + 400]
            counts.extend(int(found) for found in _COUNT.findall(window))
    return counts


def _object_streams(data: bytes, streams: list[tuple[int, int, int]]) -> list[bytes]:
    """O conteúdo descomprimido de cada fluxo de objetos, até MAX_INFLATED no total."""
    inflated: list[bytes] = []
    budget = MAX_INFLATED
    for keyword, start, end in streams:
        header = data[max(0, keyword - 1000) : keyword]
        if not _OBJSTM.search(header[header.rfind(b"obj") :] if b"obj" in header else header):
            continue
        try:
            chunk = zlib.decompressobj().decompress(data[start:end], budget)
        except zlib.error:
            continue
        inflated.append(chunk)
        budget -= len(chunk)
        if budget <= 0:
            break
    return inflated


def inspect_pdf(data: bytes) -> PdfInfo:
    encrypted = b"/Encrypt" in data
    streams = _streams(data)
    skeleton = _skeleton(data, streams)
    counts = _counts_in([body for body in _object_bodies(skeleton) if _PAGES.search(body)])
    inflated: list[bytes] = []
    if not counts:
        inflated = _object_streams(data, streams)
        counts = _counts_in(inflated)
    if counts:
        return PdfInfo(pages=max(counts), encrypted=encrypted)
    leaves = len(_PAGE.findall(skeleton)) + sum(len(_PAGE.findall(chunk)) for chunk in inflated)
    return PdfInfo(pages=leaves or None, encrypted=encrypted)
