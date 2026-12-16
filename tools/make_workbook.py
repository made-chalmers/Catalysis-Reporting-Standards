#!/usr/bin/env python3
"""Build an Excel workbook from a study folder (samples.csv, experiments.csv,
data_dictionary.csv and README.md), with drop-down lists for every label.

Usage
    python make_workbook.py templates templates/workbook.xlsx
    python make_workbook.py examples/co-oxidation-invented example.xlsx

The workbook has one sheet per table, a readme sheet and an instructions sheet.
Fill it in, then check it and export the CSV files for deposit with
    python validate.py workbook.xlsx --write-csv my_study

Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import (EXECUTION_STATUSES, NUMBER, OPTIONAL_LABELS, PURPOSES, ROLES,  # noqa: E402
                      SYNTHESIS_OUTCOMES, VALIDITIES, read_csv)

MAX_ROW = 2000

DROPDOWNS = {
    ("samples", "synthesis_outcome"): ["target_formed", "partially_formed", "unintended_material",
                                       "no_product", "not_attempted", "unknown", "NA"],
    ("experiments", "purpose"): ["screening", "optimization", "control", "blank", "repeat",
                                 "validation", "stability", "other", "unknown"],
    ("experiments", "execution_status"): ["completed", "aborted", "not_attempted"],
    ("experiments", "measurement_validity"): ["valid", "invalid", "uncertain", "unknown", "NA"],
    ("data_dictionary", "role"): sorted(ROLES),
}
assert set(DROPDOWNS[("samples", "synthesis_outcome")]) == SYNTHESIS_OUTCOMES | {"NA"}
assert set(DROPDOWNS[("experiments", "purpose")]) == PURPOSES
assert set(DROPDOWNS[("experiments", "execution_status")]) == EXECUTION_STATUSES
assert set(DROPDOWNS[("experiments", "measurement_validity")]) == VALIDITIES | {"NA"}

INSTRUCTIONS = [
    "Learning-ready experimental catalysis data, protocol version 1.0.0",
    "",
    "1. samples: one row per synthesis attempt, including attempts that failed and candidates you considered but did not make.",
    "   Spent, activated or otherwise changed material that you kept or characterised gets its own row with parent_id.",
    "2. experiments: one row per planned run, including blanks, controls, repeats, invalid runs and runs that were not carried out.",
    "   Use BLANK as sample_id for a run without a sample. Separate several samples with ; and give their roles in sample_role.",
    "3. Add one column per condition and per result to the right of the protocol columns, as numbers.",
    "   Below a detection limit, write < and the limit, for example <0.5. Never leave a cell empty: write NA if it was not measured.",
    "4. data_dictionary: one row per column you added, with its meaning, its unit (UCUM, for example K, bar, mL/min, %, 1) and its role.",
    "   The rows for synthesis_outcome and measurement_validity state your criteria. Replace the text that starts with EDIT.",
    "5. readme: how the samples were chosen, known problems, licence and how to cite.",
    "6. Check the workbook and export the files for deposit: python validate.py workbook.xlsx --write-csv my_study",
    "",
    "Labels",
    "synthesis_outcome: " + ", ".join(DROPDOWNS[("samples", "synthesis_outcome")][:-1]) + " (NA for samples derived from a parent)",
    "purpose: " + ", ".join(DROPDOWNS[("experiments", "purpose")]),
    "execution_status: " + ", ".join(DROPDOWNS[("experiments", "execution_status")]),
    "measurement_validity: " + ", ".join(DROPDOWNS[("experiments", "measurement_validity")][:-1]) + " (NA for runs not attempted)",
    "A note is required for partially_formed, unintended_material, no_product, not_attempted, aborted, invalid and uncertain.",
    "Optional labels: " + "; ".join(f"{k}: {', '.join(sorted(v))}" for k, v in OPTIONAL_LABELS.items()),
]

README_FIELDS = ["Study title", "Protocol", "Study", "Contact", "How the samples were chosen",
                 "Known problems", "Licence and citation"]


def column_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def cell(reference: str, value: str, style: int = 0, numeric: bool = False) -> str:
    if value == "":
        return ""
    if numeric and NUMBER.match(value):
        return f'<c r="{reference}" s="{style}"><v>{value}</v></c>'
    return (f'<c r="{reference}" t="inlineStr" s="{style}"><is>'
            f'<t xml:space="preserve">{escape(value)}</t></is></c>')


def sheet_xml(rows: list[list[str]], widths: list[int], numeric_columns: set[int],
              text_columns: set[int], validations: list[tuple[int, list[str]]], freeze: bool) -> str:
    parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
             'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">']
    if freeze:
        parts.append('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
                     'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>')
    if widths:
        parts.append("<cols>")
        for index, width in enumerate(widths):
            style = ' style="2"' if index in text_columns else ""
            parts.append(f'<col min="{index + 1}" max="{index + 1}" width="{width}" customWidth="1"{style}/>')
        parts.append("</cols>")
    parts.append("<sheetData>")
    for r, row in enumerate(rows, start=1):
        cells = []
        for c, value in enumerate(row):
            if r == 1 and freeze:
                style = 1
            elif c in text_columns:
                style = 2
            else:
                style = 3 if not freeze else 0
            cells.append(cell(f"{column_letter(c)}{r}", value, style, numeric=c in numeric_columns and r > 1))
        parts.append(f'<row r="{r}">{"".join(cells)}</row>')
    parts.append("</sheetData>")
    if validations:
        parts.append(f'<dataValidations count="{len(validations)}">')
        for c, options in validations:
            letter = column_letter(c)
            parts.append(f'<dataValidation type="list" allowBlank="1" showErrorMessage="1" '
                         f'sqref="{letter}2:{letter}{MAX_ROW}"><formula1>"{",".join(options)}"</formula1>'
                         f'</dataValidation>')
        parts.append("</dataValidations>")
    parts.append("</worksheet>")
    return "".join(parts)


STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFE7EEF7"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="4">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="49" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyNumberFormat="1"/>
<xf numFmtId="49" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def readme_rows(path: Path) -> list[list[str]]:
    """Read README.md sections into (field, value) rows for the readme sheet."""
    values = {field: "" for field in README_FIELDS}
    if path.exists():
        current = None
        text = path.read_text(encoding="utf-8-sig")
        for line in text.splitlines():
            if line.startswith("# "):
                values["Study title"] = line[2:].strip()
            elif line.startswith("## "):
                current = line[3:].strip()
                values.setdefault(current, "")
            elif current is not None:
                values[current] = (values[current] + "\n" + line).strip()
            elif line.strip():
                values["Protocol"] = (values["Protocol"] + " " + line.strip()).strip()
    return [["field", "value"]] + [[k, v] for k, v in values.items()]


def build(study: Path, output: Path) -> None:
    tables = {name: read_csv(study / f"{name}.csv") for name in ("samples", "experiments", "data_dictionary")}
    dictionary = tables["data_dictionary"]
    units = {row["column"]: row.get("unit_ucum", "") for row in dictionary.rows}

    sheets: list[tuple[str, str]] = []
    sheets.append(("instructions", sheet_xml([[line] for line in INSTRUCTIONS], [140], set(), set(), [], False)))
    sheets.append(("readme", sheet_xml(readme_rows(study / "README.md"), [28, 110], set(), set(), [], True)))
    for name, table in tables.items():
        rows = [table.header] + [[row.get(c, "") for c in table.header] for row in table.rows]
        numeric = {i for i, c in enumerate(table.header) if units.get(c)}
        text = {i for i, c in enumerate(table.header) if c == "date" or c.endswith("_id")}
        validations = [(i, DROPDOWNS[(name, c)]) for i, c in enumerate(table.header) if (name, c) in DROPDOWNS]
        for i, c in enumerate(table.header):
            for prefix, options in OPTIONAL_LABELS.items():
                if c == prefix or c.startswith(prefix + "_"):
                    validations.append((i, sorted(options) + ["NA"]))
        widths = [max(12, min(60, max((len(r[i]) for r in rows if i < len(r)), default=10) + 2))
                  for i in range(len(table.header))]
        sheets.append((name, sheet_xml(rows, widths, numeric, text, validations, True)))

    content_types = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
                     '<Default Extension="xml" ContentType="application/xml"/>',
                     '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
                     '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>']
    workbook = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>']
    relations = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
    for index, (name, _) in enumerate(sheets, start=1):
        content_types.append(f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
                             'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
        workbook.append(f'<sheet name="{name}" sheetId="{index}" r:id="rId{index}"/>')
        relations.append(f'<Relationship Id="rId{index}" '
                         'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                         f'Target="worksheets/sheet{index}.xml"/>')
    relations.append(f'<Relationship Id="rId{len(sheets) + 1}" '
                     'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
                     'Target="styles.xml"/>')
    content_types.append("</Types>")
    workbook.append("</sheets></workbook>")
    relations.append("</Relationships>")
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                 'relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "".join(content_types))
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", "".join(workbook))
        archive.writestr("xl/_rels/workbook.xml.rels", "".join(relations))
        archive.writestr("xl/styles.xml", STYLES)
        for index, (_, xml) in enumerate(sheets, start=1):
            archive.writestr(f"xl/worksheets/sheet{index}.xml", xml)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build an Excel workbook from a study folder.")
    parser.add_argument("study", type=Path, help="folder with samples.csv, experiments.csv and data_dictionary.csv")
    parser.add_argument("output", type=Path, help="the .xlsx file to write")
    args = parser.parse_args()
    missing = [n for n in ("samples", "experiments", "data_dictionary") if not (args.study / f"{n}.csv").exists()]
    if missing:
        print(f"ERROR: {args.study} lacks {', '.join(m + '.csv' for m in missing)}", file=sys.stderr)
        return 2
    build(args.study, args.output)
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
