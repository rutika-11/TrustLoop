"""Safe PDF and TXT document validation and text extraction."""

from dataclasses import dataclass
import hashlib
import io
from pathlib import Path

from pypdf import PdfReader

from app.core.config import get_settings
from app.core.exceptions import AppError

ALLOWED_EXTENSIONS = {".pdf", ".txt"}
ALLOWED_MIME_TYPES = {
    ".pdf": {"application/pdf", "application/x-pdf"},
    ".txt": {"text/plain", "application/octet-stream"},
}
MAX_EXTRACTED_CHARS = 40_000
MAX_PDF_PAGES = 25


@dataclass(frozen=True)
class ParsedDocument:
    """Safely extracted document metadata and plain text."""

    filename: str
    file_type: str
    size_bytes: int
    sha256_hash: str
    extracted_text: str
    parse_status: str


def _sanitize_filename(raw_name: str | None) -> str:
    name = Path(raw_name or "document").name
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in name)
    return cleaned[:200] or "document"


def parse_uploaded_document(
    *,
    filename: str | None,
    content_type: str | None,
    raw_bytes: bytes,
) -> ParsedDocument:
    """Validate file type, MIME, magic bytes, and size (<= 5 MB), then extract text safely."""
    settings = get_settings()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024

    safe_name = _sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            "Unsupported file type. Only .pdf and .txt documents are allowed.",
            status_code=415,
            code="unsupported_file_type",
        )

    size_bytes = len(raw_bytes)
    if size_bytes == 0:
        raise AppError("Uploaded document is empty.", status_code=400, code="empty_file")
    if size_bytes > max_bytes:
        raise AppError(
            f"Document exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
            status_code=413,
            code="file_too_large",
        )

    mime = (content_type or "").split(";", 1)[0].strip().lower()
    if mime and mime not in ALLOWED_MIME_TYPES[ext]:
        raise AppError(
            f"MIME type '{mime}' does not match '{ext}' extension.",
            status_code=415,
            code="mime_mismatch",
        )

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()

    if ext == ".pdf":
        # Magic-byte signature check
        if not raw_bytes.lstrip().startswith(b"%PDF-"):
            raise AppError(
                "Invalid PDF signature. File is not a valid PDF document.",
                status_code=400,
                code="invalid_pdf_signature",
            )
        try:
            reader = PdfReader(io.BytesIO(raw_bytes))
            if reader.is_encrypted:
                raise AppError(
                    "Encrypted/password-protected PDFs cannot be analyzed automatically.",
                    status_code=400,
                    code="encrypted_pdf",
                )
            chunks: list[str] = []
            for page in reader.pages[:MAX_PDF_PAGES]:
                text = (page.extract_text() or "").strip()
                if text:
                    chunks.append(text)
                if sum(len(c) for c in chunks) >= MAX_EXTRACTED_CHARS:
                    break
            extracted = "\n\n".join(chunks)[:MAX_EXTRACTED_CHARS].strip()
        except AppError:
            raise
        except Exception as exc:
            raise AppError(
                f"Could not parse PDF document ({exc.__class__.__name__}). File may be corrupted.",
                status_code=400,
                code="corrupted_pdf",
            ) from exc

        return ParsedDocument(
            filename=safe_name,
            file_type="pdf",
            size_bytes=size_bytes,
            sha256_hash=sha256_hash,
            extracted_text=extracted,
            parse_status="parsed" if extracted else "empty_text",
        )

    # TXT validation: reject binary/executable payloads with null bytes
    if b"\x00" in raw_bytes:
        raise AppError(
            "Invalid TXT file: binary content detected.",
            status_code=400,
            code="invalid_txt_binary",
        )
    try:
        extracted = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        try:
            extracted = raw_bytes.decode("latin-1")
        except UnicodeDecodeError as exc:
            raise AppError(
                "Could not decode text document as UTF-8.",
                status_code=400,
                code="invalid_text_encoding",
            ) from exc

    extracted = extracted[:MAX_EXTRACTED_CHARS].strip()
    return ParsedDocument(
        filename=safe_name,
        file_type="txt",
        size_bytes=size_bytes,
        sha256_hash=sha256_hash,
        extracted_text=extracted,
        parse_status="parsed" if extracted else "empty_text",
    )
