#!/usr/bin/env python3
"""Build _data/corpus/documents.yml from tech_metadata.xlsx (stdlib only)."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_xlsx_rows(path: Path):
    with ZipFile(path) as z:
        ss = ET.fromstring(z.read("xl/sharedStrings.xml"))
        strings = []
        for si in ss.findall("m:si", NS):
            texts = [
                t.text or ""
                for t in si.iter(
                    "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
                )
            ]
            strings.append("".join(texts))
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))

    def cell_val(c):
        t = c.attrib.get("t")
        v = c.find("m:v", NS)
        if v is None or v.text is None:
            return None
        if t == "s":
            return strings[int(v.text)]
        return v.text

    rows = []
    for row in sheet.findall("m:sheetData/m:row", NS):
        vals = {}
        for c in row.findall("m:c", NS):
            ref = c.attrib["r"]
            col = re.match(r"[A-Z]+", ref).group(0)
            vals[col] = cell_val(c)
        if vals:
            rows.append(vals)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--metadata",
        type=Path,
        default=Path("_data/corpus/tech_metadata.xlsx"),
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=Path("_data/corpus/documents.yml"),
    )
    ap.add_argument("--also-example", action="store_true")
    args = ap.parse_args()

    rows = read_xlsx_rows(args.metadata)
    header = rows[0]
    inv = {str(v).strip().lower(): k for k, v in header.items() if v}
    fn_col = inv["filename"]
    tech_col = inv["technology"]
    year_col = inv["year"]

    lines = [
        "# Generated from tech_metadata.xlsx. filename relative to files/.",
        "",
    ]
    n = 0
    for r in rows[1:]:
        fn = r.get(fn_col)
        if not fn:
            continue
        name = Path(str(fn)).stem
        year = r.get(year_col)
        year_i = int(float(year)) if year is not None else None
        tech = r.get(tech_col)
        lines.extend(
            [
                f"- Name: {name}",
                f"  title: {name}",
                f"  filename: pdfs/{fn}",
                "  reader: pdf",
                "  strategy: pub_dialogue.v1",
                f"  year: {year_i}",
                f"  technology: {tech}",
                f"  doc_id: {fn}",
                "",
            ]
        )
        n += 1

    text = "\n".join(lines)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text)
    if args.also_example:
        example = args.out.with_name("documents.example.yml")
        example.write_text(text)
    print(f"wrote {n} documents → {args.out}")


if __name__ == "__main__":
    main()
