"""Build independent document sets from a small, editable seed."""
import csv
from pathlib import Path

import pymupdf as pdf
from openpyxl import Workbook

INK = (.09, .12, .23)
TEAL = (0, .42, .42)
SHAPES = [
    [(80, 200), (220, 180), (245, 225), (90, 260)],
    [(380, 180), (520, 200), (510, 260), (355, 225)],
    [(210, 135), (390, 135), (370, 177), (230, 177)],
    [(65, 144), (290, 80), (535, 144), (509, 150), (290, 101), (91, 150)],
    [(120, 190), (300, 158), (480, 190), (430, 247), (300, 193), (170, 247)],
    [(240, 90), (300, 90), (413, 260), (315, 260)],
]


def sheet(book, title, footer):
    p = book.new_page(width=600, height=340)
    p.insert_text((24, 36), title, fontsize=17, fontname="hebo", color=INK)
    p.draw_line((24, 50), (576, 50), color=TEAL)
    p.insert_text((24, 320), footer + "    /    SYNTHETIC    /    NO MAINTENANCE USE", fontsize=10)
    return p


def generate(root):
    with Path("parts.csv").open() as file:
        parts = list(csv.DictReader(file))
    for model in ("787-8", "787-9"):
        for rev in "AB":
            folder = root / model / rev
            (folder / "records").mkdir(parents=True, exist_ok=True)
            book = Workbook()
            rows = book.active
            rows.title = "Components"
            rows.append(["key", "name", "aliases", "system", "number", "drawing", "callout"])
            manual, drawings, record = pdf.open(), pdf.open(), pdf.open()
            label = f"{model}   /   REV {rev}"
            scan = sheet(record, "Archive register   /   " + label, label)
            for i, part in enumerate(parts):
                code = f"{model[-1]}{rev}-{21+i}"
                number, drawing = "DEMO-" + code, "FIG-" + code
                call = f"C{11+i+(10 if rev == 'B' else 0)}"
                rows.append([part[k] for k in ("key", "name", "aliases", "system")] +
                            [number, drawing, call])
                p = sheet(manual, part["name"] + "   /   " + number, label)
                p.insert_text((28, 100), part["system"], fontsize=16, color=TEAL)
                p.insert_textbox((28, 130, 570, 240), part["description"], fontsize=17)
                p.insert_text((28, 270), "See " + drawing + "   /   " + call)
                p = sheet(drawings, drawing + "   /   " + number, label)
                grid = p.new_shape()
                for x in range(30, 580, 20):
                    for y in range(70, 300, 20):
                        grid.draw_circle((x, y), .65)
                grid.finish(color=None, fill=(.78, .81, .87))
                grid.commit()
                shape = SHAPES[i]
                p.draw_polyline(shape, color=INK, fill=(.64, .94, .87), width=2)
                point = shape[1]
                p.draw_polyline([point, (462, 82), (490, 82)], closePath=False, color=TEAL)
                p.draw_circle(point, 4, fill=TEAL, color=None)
                p.insert_text((495, 87), call, fontsize=15, fontname="hebo")
                scan.insert_text((35, 85+i*38), f"{number}     {part['name']}     {call}", fontsize=17)
            book.save(folder / "catalog.xlsx")
            manual.save(folder / "Manual.pdf", deflate=True)
            drawings.save(folder / "Drawings.pdf", deflate=True, garbage=4)
            scan.get_pixmap(matrix=pdf.Matrix(2, 2)).save(str(folder / "records/register.png"))


if __name__ == "__main__":
    generate(Path("demo"))
