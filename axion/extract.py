import datetime
import hashlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import openpyxl

CACHE = Path(tempfile.gettempdir()) / "axion_text_cache"
MIN_TEXT_CHARS = 200
SUPPORTED = {".pdf", ".xlsx", ".csv", ".txt", ".md"}


def dataroom_texts(folder: Path) -> dict[str, str]:
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED)
    return {str(p.relative_to(folder)): document_text(p) for p in files}


def document_text(path: Path) -> str:
    CACHE.mkdir(exist_ok=True)
    key = hashlib.sha256(path.read_bytes()).hexdigest()
    cached = CACHE / f"{key}.txt"
    if cached.exists():
        return cached.read_text()
    text = _convert(path)
    cached.write_text(text)
    return text


def _convert(path: Path) -> str:
    match path.suffix.lower():
        case ".pdf":
            return _pdf(path)
        case ".xlsx":
            return _xlsx(path)
    return path.read_text(errors="replace")


def _pdf(path: Path) -> str:
    out = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout
    pages = [_squeeze(p) for p in out.split("\f")]
    if sum(len(p) for p in pages) >= MIN_TEXT_CHARS:
        return _join_pages(pages)
    return "[scanned document, text from OCR]\n" + _join_pages(_ocr(path))


def _ocr(path: Path) -> list[str]:
    langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()
    lang = "+".join(l for l in ("eng", "nld", "fra", "deu") if l in langs) or "eng"
    tmp = Path(tempfile.mkdtemp())
    try:
        subprocess.run(["pdftoppm", "-r", "300", "-png", str(path), str(tmp / "p")], check=True)
        return [
            subprocess.run(["tesseract", str(img), "-", "-l", lang], capture_output=True, text=True).stdout
            for img in sorted(tmp.glob("p*.png"))
        ]
    finally:
        shutil.rmtree(tmp)


def _join_pages(pages: list[str]) -> str:
    return "\n".join(f"--- page {i} ---\n{p.strip()}" for i, p in enumerate(pages, 1) if p.strip())


def _squeeze(text: str) -> str:
    lines = (re.sub(r"[ \t]{2,}", "  ", line).rstrip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def _xlsx(path: Path) -> str:
    values = openpyxl.load_workbook(path, data_only=True)
    formulas = openpyxl.load_workbook(path)
    out: list[str] = []
    for ws in values.worksheets:
        hidden = "" if ws.sheet_state == "visible" else f" ({ws.sheet_state})"
        out.append(f"## sheet {ws.title}{hidden}")
        for row in ws.iter_rows():
            cells = [_cell(c, formulas[ws.title][c.coordinate]) for c in row]
            cells = [c for c in cells if c]
            if cells:
                out.append(f"row {row[0].row}: " + " | ".join(cells))
    return "\n".join(out)


def _cell(cell, formula_cell) -> str:
    text = _value(cell.value)
    formula = formula_cell.value
    if isinstance(formula, str) and formula.startswith("="):
        text = f"{text} [{formula}]"
    if cell.comment:
        text += f" [comment: {cell.comment.text.strip()}]"
    return f"{cell.column_letter}={text}" if text else ""


def _value(v) -> str:
    match v:
        case None:
            return ""
        case datetime.datetime() if v.time() == datetime.time():
            return v.date().isoformat()
        case datetime.datetime() | datetime.date():
            return v.isoformat()
    return str(v)

