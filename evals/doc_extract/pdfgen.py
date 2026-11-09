"""Os PDFs das 15 notas sintéticas, feitos aqui mesmo a partir do texto de cada caso (cases.json), sem biblioteca.

Um PDF 1.4 mínimo: páginas A4, fonte Helvetica (WinAnsi, para os acentos), uma linha de texto por linha do caso.
Linhas que começam com "# " saem em negrito. O mesmo texto dá sempre os mesmos bytes (nada de data de criação), e um
teste confere que os arquivos em evals/doc_extract/documents/ estão em dia com o cases.json.

    python scripts/run_evals.py documents     # gera de novo os PDFs
"""

from typing import Any

PAGE_WIDTH, PAGE_HEIGHT = 595, 842
MARGIN_X, TOP = 40, 800
LINE_HEIGHT = 13
FONT_SIZE, TITLE_SIZE = 9, 11


def _escape(text: str) -> bytes:
    raw = text.encode("cp1252", errors="replace")
    return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _content(lines: list[str]) -> bytes:
    out = [b"BT", f"{MARGIN_X} {TOP} Td".encode(), f"{LINE_HEIGHT} TL".encode()]
    for line in lines:
        if line.startswith("# "):
            out.append(f"/F2 {TITLE_SIZE} Tf".encode())
            out.append(b"(" + _escape(line[2:]) + b") Tj T*")
        else:
            out.append(f"/F1 {FONT_SIZE} Tf".encode())
            out.append(b"(" + _escape(line) + b") Tj T*")
    out.append(b"ET")
    return b"\n".join(out) + b"\n"


def build_pdf(pages: list[list[str]]) -> bytes:
    """Os bytes do PDF: uma página por lista de linhas."""
    if not pages:
        raise ValueError("o documento precisa de pelo menos uma página")
    objects: list[bytes] = []
    page_count = len(pages)
    first_page = 5  # 1 catálogo, 2 árvore de páginas, 3 e 4 fontes; depois, página e conteúdo, aos pares
    kids = " ".join(f"{first_page + 2 * index} 0 R" for index in range(page_count))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {page_count} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    for index, lines in enumerate(pages):
        content_ref = first_page + 2 * index + 1
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_ref} 0 R >>"
            ).encode()
        )
        stream = _content(lines)
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"endstream")
    body = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(body)
    body += f"xref\n0 {len(objects) + 1}\n".encode()
    body += b"0000000000 65535 f \n"
    for offset in offsets:
        body += f"{offset:010d} 00000 n \n".encode()
    body += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(body)


def document_pages(case: dict[str, Any]) -> list[list[str]]:
    return [list(page) for page in case["document"]["pages"]]
