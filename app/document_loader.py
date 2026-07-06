from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fastapi import UploadFile


ALLOWED_UPLOAD_SUFFIXES = {".pdf", ".docx"}
PDF_CONTENT_TYPES = {"application/pdf"}
DOCX_CONTENT_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/zip",
    "application/octet-stream",
}


def _is_pdf(raw: bytes) -> bool:
    return raw.lstrip().startswith(b"%PDF-")


def _is_docx(raw: bytes) -> bool:
    import zipfile

    if not raw.startswith(b"PK"):
        return False
    try:
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile:
        return False
    return "[Content_Types].xml" in names and "word/document.xml" in names


def _detect_upload_type(raw: bytes, filename: str, content_type: str) -> str | None:
    suffix = Path(filename).suffix.lower()
    content_type = content_type.split(";")[0].lower()

    if suffix == ".pdf" or content_type in PDF_CONTENT_TYPES or _is_pdf(raw):
        return ".pdf" if _is_pdf(raw) else None

    if suffix == ".docx" or content_type in DOCX_CONTENT_TYPES or _is_docx(raw):
        return ".docx" if _is_docx(raw) else None

    return None


def _extract_docx(raw: bytes) -> str:
    from docx import Document
    from docx.document import Document as DocumentObject
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table, _Cell
    from docx.text.paragraph import Paragraph

    try:
        document = Document(BytesIO(raw))
    except Exception as exc:
        raise ValueError("DOCX 文件无法解析，请确认文件未损坏且为 .docx 格式") from exc

    def iter_blocks(parent):
        if isinstance(parent, DocumentObject):
            parent_element = parent.element.body
        elif isinstance(parent, _Cell):
            parent_element = parent._tc
        else:
            parent_element = parent._element

        for child in parent_element.iterchildren():
            if isinstance(child, CT_P):
                yield Paragraph(child, parent)
            elif isinstance(child, CT_Tbl):
                yield Table(child, parent)

    def collect_blocks(parent) -> list[str]:
        chunks: list[str] = []
        for block in iter_blocks(parent):
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if text:
                    chunks.append(text)
                continue

            for row in block.rows:
                cells: list[str] = []
                seen_cells: set[int] = set()
                for cell in row.cells:
                    cell_id = id(cell._tc)
                    if cell_id in seen_cells:
                        continue
                    seen_cells.add(cell_id)
                    cell_text = " / ".join(collect_blocks(cell)).strip()
                    if cell_text:
                        cells.append(cell_text)
                if cells:
                    chunks.append(" | ".join(cells))
        return chunks

    chunks: list[str] = []
    chunks.extend(collect_blocks(document))
    for section in document.sections:
        chunks.extend(collect_blocks(section.header))
        chunks.extend(collect_blocks(section.footer))
    return "\n".join(chunks).strip()


def _extract_pdf(raw: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(raw))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise ValueError("PDF 文件已加密，无法解析文本") from exc
    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n\n".join(page.strip() for page in pages if page.strip()).strip()
    if not text:
        raise ValueError("PDF 未提取到文本，可能是扫描件图片版，请先 OCR 或转为可复制文本")
    return text


async def extract_upload_text(file: UploadFile) -> str:
    raw = await file.read()
    filename = file.filename or ""
    upload_type = _detect_upload_type(raw, filename, file.content_type or "")

    if upload_type not in ALLOWED_UPLOAD_SUFFIXES:
        raise ValueError("仅支持 .pdf / .docx 文件")

    if upload_type == ".pdf":
        return _extract_pdf(raw)

    if upload_type == ".docx":
        return _extract_docx(raw)

    raise ValueError("仅支持 .pdf / .docx 文件")
