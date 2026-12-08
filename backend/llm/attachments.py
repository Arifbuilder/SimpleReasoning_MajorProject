"""Shared helpers for handling uploaded images, PDFs, and text/code files."""

import base64
from io import BytesIO
from pypdf import PdfReader
from llm.base import LLMProviderError

MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB per file

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".html",
    ".css",
    ".xml",
    ".yaml",
    ".yml",
    ".log",
    ".sql",
    ".java",
    ".c",
    ".cpp",
    ".h",
}


def is_image_mime(mime_type: str) -> bool:
    """Return True if the MIME type represents an image."""
    return mime_type.lower().startswith("image/")


def is_pdf_mime(mime_type: str, filename: str = "") -> bool:
    """Return True if the attachment is a PDF document."""
    return mime_type.lower() == "application/pdf" or filename.lower().endswith(".pdf")


def is_text_attachment(mime_type: str, filename: str = "") -> bool:
    """Return True if the attachment can be decoded as UTF-8 text."""
    lower_mime = mime_type.lower()
    if lower_mime.startswith("text/") or lower_mime in {
        "application/json",
        "application/xml",
        "application/javascript",
    }:
        return True
    return any(filename.lower().endswith(ext) for ext in TEXT_EXTENSIONS)


def decode_base64_bytes(data: str, filename: str) -> bytes:
    """Decode base64 file bytes and enforce the per-file size limit."""
    try:
        raw = base64.b64decode(data, validate=True)
    except Exception as exc:
        raise LLMProviderError(f"Invalid base64 data for attachment '{filename}'.", status_code=400) from exc

    if len(raw) > MAX_ATTACHMENT_BYTES:
        raise LLMProviderError(
            f"Attachment '{filename}' exceeds the 10 MB limit.",
            status_code=400,
        )
    return raw


def extract_text_content(attachment: dict) -> str:
    """Extract readable text from a text/code file or PDF attachment."""
    name = attachment["name"]
    mime_type = attachment["mime_type"]
    raw = decode_base64_bytes(attachment["data"], name)

    if is_pdf_mime(mime_type, name):
        try:
            reader = PdfReader(BytesIO(raw))
            pages = [(page.extract_text() or "").strip() for page in reader.pages]
            text = "\n\n".join(p for p in pages if p)
            if not text:
                return f"[Attached PDF '{name}' contained no extractable text.]"
            return f"[Attached PDF: {name}]\n{text}"
        except Exception as exc:
            raise LLMProviderError(f"Could not read PDF '{name}': {exc}", status_code=400) from exc

    if is_text_attachment(mime_type, name):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        return f"[Attached file: {name}]\n{text}"

    raise LLMProviderError(
        f"Unsupported file type '{mime_type}' for '{name}'. Supported: images, PDF, and text/code files.",
        status_code=400,
    )


def merge_text_and_files(content: str, attachments: list[dict], include_pdf_as_text: bool = True) -> str:
    """Combine a message's text with extracted text from non-image attachments."""
    blocks: list[str] = []
    if content.strip():
        blocks.append(content.strip())

    for att in attachments:
        mime = att["mime_type"]
        name = att["name"]
        if is_image_mime(mime):
            continue
        if is_pdf_mime(mime, name) and not include_pdf_as_text:
            continue
        blocks.append(extract_text_content(att))

    return "\n\n".join(blocks)
