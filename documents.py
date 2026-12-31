"""Read trusted, locally organised archives. Only expose indexed page previews."""
import io
import re
import subprocess

import pymupdf
from openpyxl import load_workbook
from PIL import Image


def ocr(image):
    return subprocess.run(["tesseract", "stdin", "stdout", "--psm", "6"],
                          input=image, capture_output=True, timeout=20,
                          check=True).stdout.decode().strip()


def read_image(raw):
    with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG"]) as img:
        if img.width * img.height > 12_000_000:
            raise ValueError("Image exceeds 12 megapixels")
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "PNG")
        return buf.getvalue()


def normal(s):
    return " ".join(re.findall("[a-z0-9]+", s.lower()))


def cited(identifier, text):
    return f" {normal(identifier)} " in f" {normal(text)} "


def pages(path):
    if path.suffix.lower() == ".pdf":
        with pymupdf.open(path) as doc:
            for page in doc:
                scale = min(2.5, 1800 / max(page.rect.width, page.rect.height))
                image = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).tobytes()
                text = page.get_text().strip()
                yield page.number + 1, text or ocr(image), image, not text
    elif path.suffix.lower() in (".png", ".jpeg", ".jpg"):
        image = read_image(path.read_bytes())
        yield 1, ocr(image), image, True


def catalog(path):
    book = load_workbook(path, read_only=True, data_only=True)
    sheet = book.active
    rows = sheet.values
    fields = list(next(rows))
    required = {"key", "name", "aliases", "system", "number", "drawing", "callout"}
    if not required.issubset(fields):
        raise ValueError(f"Missing columns in {path}")
    parts = []
    for index, values in enumerate(rows, 2):
        if not any(values):
            continue
        item = {k: str(v or "").strip() for k, v in zip(fields, values) if k in required}
        for k in required - {"aliases"}:
            if not normal(item.get(k, "")):
                raise ValueError(f"Missing {k} in {path} row {index}")
        if any(normal(old[k]) == normal(item[k]) for old in parts for k in ("key", "number")):
            raise ValueError(f"Duplicate identity in {path} row {index}")
        item["row"] = f"{path.name} · {sheet.title} · row {index}"
        item["sources"] = []
        parts.append(item)
    book.close()
    if not parts:
        raise ValueError(f"Empty catalog in {path}")
    return parts


def ingest(folder, previews):
    parts = catalog(folder / "catalog.xlsx")
    for file in sorted(folder.rglob("*")):
        if not file.is_file():
            continue
        for n, text, image, scanned in pages(file):
            source = str(file.relative_to(folder))
            kind = {"manual": "Manual", "drawings": "Drawing"}.get(file.stem.lower(), "Record")
            links = [p for p in parts if cited(p["number"], text) or
                     (cited(p["drawing"], text) and cited(p["callout"], text))]
            if not links:
                continue
            url = f"/pages/{len(previews)}"
            previews[url] = image
            for part in links:
                lines = text.splitlines()
                excerpt = text if len(links) == 1 else "\n".join(
                    line for line in lines if cited(part["number"], line))
                if not excerpt:
                    continue
                part["sources"].append(dict(file=source, page=n, kind=kind, url=url,
                                            ocr=scanned, text=excerpt))
    return parts


def visual(raw):
    """Contrast-normalised layout descriptor for aligned, full-page images."""
    import numpy as np
    with Image.open(io.BytesIO(raw)) as img:
        pixels = np.asarray(img.convert("L").resize((48, 32)), dtype=float)
    pixels -= pixels.mean()
    return pixels.ravel() / max(1, np.linalg.norm(pixels))
