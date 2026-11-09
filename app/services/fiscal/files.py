"""Que arquivo chegou, pelos primeiros bytes (nunca só pelo nome ou pelo tipo que o navegador diz)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Media:
    name: str  # "xml", "pdf", "jpeg", "png" ou "webp"
    content_type: str
    extension: str

    @property
    def is_image(self) -> bool:
        return self.name in ("jpeg", "png", "webp")


MEDIA: dict[str, Media] = {
    "xml": Media("xml", "application/xml", "xml"),
    "pdf": Media("pdf", "application/pdf", "pdf"),
    "jpeg": Media("jpeg", "image/jpeg", "jpg"),
    "png": Media("png", "image/png", "png"),
    "webp": Media("webp", "image/webp", "webp"),
}
_HEIF_BRANDS = (b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1", b"avif")
_UTF8_BOM = b"\xef\xbb\xbf"


def sniff(data: bytes) -> Media | None:
    """O tipo do arquivo pelo começo dele. Fora da lista (GIF, HEIC, Word...): None."""
    if data.startswith(b"\xff\xd8\xff"):
        return MEDIA["jpeg"]
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return MEDIA["png"]
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return MEDIA["webp"]
    if b"%PDF-" in data[:1024]:  # o padrão aceita alguns bytes antes do cabeçalho
        return MEDIA["pdf"]
    head = data[:512]
    if head.startswith(_UTF8_BOM):
        head = head[len(_UTF8_BOM) :]
    if head.lstrip(b" \t\r\n").startswith(b"<") or head.startswith((b"\xff\xfe<\x00", b"\xfe\xff\x00<")):
        return MEDIA["xml"]
    return None


def is_heif(data: bytes) -> bool:
    """Foto do iPhone em HEIC/HEIF (ou AVIF): a caixa `ftyp` logo no começo."""
    return len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in _HEIF_BRANDS


def clean_file_name(raw: str | None, fallback: str) -> str:
    """O nome que o dono deu ao arquivo, só para mostrar e para o pacote do contador: sem pastas, sem caracteres
    de controle, com até 120 caracteres. O arquivo no disco nunca usa esse nome."""
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(c for c in name if c.isprintable() and c not in '<>:"|?*').strip(" .")
    return name[:120] or fallback
