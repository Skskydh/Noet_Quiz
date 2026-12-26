"""
Unified document & image text extractor supporting:
  - .txt / .md (plain text notes)
  - .pdf (via PyMuPDF / pymupdf; with OCR fallback per scanned page!)
  - .docx (via python-docx)
  - .png / .jpg / .jpeg / .webp / .bmp (via built-in Windows Media OCR)
"""
from __future__ import annotations

import io
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}
OCR_SCRIPT = Path(__file__).resolve().parent / "ocr_winrt.ps1"


def _clean_extracted_text(text: str) -> str:
    if not text:
        return ""
    s = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse broken line-wraps inside paragraphs while preserving paragraph breaks
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    lines = []
    for line in s.split("\n"):
        ln = line.strip()
        if ln:
            lines.append(ln)
        elif lines and lines[-1] != "":
            lines.append("")
    # Join single-newline wrapped prose into readable sentences
    out_paras: list[str] = []
    buf: list[str] = []
    for ln in lines:
        if ln == "":
            if buf:
                out_paras.append(" ".join(buf))
                buf = []
        else:
            buf.append(ln)
    if buf:
        out_paras.append(" ".join(buf))
    return "\n\n".join(out_paras).strip()


def _preprocess_image_for_ocr(img_bytes: bytes, dest_path: Path) -> None:
    """Improve contrast & upscale small screenshots before Windows OCR."""
    img = Image.open(io.BytesIO(img_bytes))
    img = ImageOps.exif_transpose(img).convert("L")  # grayscale
    w, h = img.size
    if w < 1200:
        scale = min(2.5, 1400 / max(1, w))
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    img = ImageOps.autocontrast(img, cutoff=1)
    img.save(str(dest_path), format="PNG")


def run_windows_ocr(img_bytes: bytes) -> str:
    """Run offline Windows.Media.Ocr.OcrEngine via bundled PowerShell script."""
    import sys

    if sys.platform != "win32":
        raise RuntimeError(
            "OCR gambar bawaan saat ini hanya tersedia di Windows (Windows.Media.Ocr). "
            "Unggah file PDF berbasis teks, DOCX, TXT, atau MD."
        )
    if not OCR_SCRIPT.exists():
        raise RuntimeError("Skrip OCR Windows tidak ditemukan.")
    with tempfile.TemporaryDirectory() as td:
        img_path = Path(td) / "ocr_input.png"
        _preprocess_image_for_ocr(img_bytes, img_path)
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(OCR_SCRIPT),
                "-ImagePath",
                str(img_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=35,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(f"Gagal membaca teks dari gambar (OCR): {err[:220]}")
        return _clean_extracted_text(proc.stdout)


def extract_text_from_file(filename: str, raw_bytes: bytes) -> tuple[str, str]:
    """
    Extract readable text from uploaded bytes.
    Returns (cleaned_text, file_kind).
    """
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Format file `{ext}` belum didukung. Gunakan `.pdf`, `.docx`, `.txt`, `.md`, `.png`, `.jpg`, atau `.webp`."
        )

    if ext in {".txt", ".md"}:
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                return _clean_extracted_text(raw_bytes.decode(enc)), "text"
            except UnicodeDecodeError:
                continue
        return _clean_extracted_text(raw_bytes.decode("utf-8", errors="ignore")), "text"

    if ext == ".docx":
        import docx

        doc = docx.Document(io.BytesIO(raw_bytes))
        chunks = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        # Also pull text from tables inside Word docs
        for tbl in doc.tables:
            for row in tbl.rows:
                vals = [c.text.strip() for c in row.cells if c.text.strip()]
                if vals:
                    chunks.append(" | ".join(dict.fromkeys(vals)))
        return _clean_extracted_text("\n\n".join(chunks)), "docx"

    if ext == ".pdf":
        import pymupdf

        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
        page_texts: list[str] = []
        for page_idx, page in enumerate(doc):
            if page_idx >= 25:  # safety cap for very large PDFs
                break
            t = page.get_text("text").strip()
            if len(t) >= 25:
                page_texts.append(t)
            else:
                # Scanned PDF page -> try OCR fallback!
                try:
                    pix = page.get_pixmap(dpi=160)
                    ocr_t = run_windows_ocr(pix.tobytes("png"))
                    if ocr_t:
                        page_texts.append(ocr_t)
                except Exception:
                    pass
        doc.close()
        return _clean_extracted_text("\n\n".join(page_texts)), "pdf"

    # Images
    return run_windows_ocr(raw_bytes), "image"
