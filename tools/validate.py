#!/usr/bin/env python3
"""Check a study folder or workbook against the reporting protocol for
learning-ready experimental catalysis data (version 1.0.0).

Usage
    python validate.py STUDY_FOLDER
    python validate.py STUDY_WORKBOOK.xlsx
    python validate.py STUDY_WORKBOOK.xlsx --write-csv OUTPUT_FOLDER

A study folder holds samples.csv, experiments.csv, data_dictionary.csv and
README.md. A workbook holds the same tables as sheets (see templates/). The
script uses only the Python standard library and needs Python 3.9 or newer.

The checks concern structure and internal consistency: unique IDs, known
samples, allowed labels, units for every number, and labels that cannot
contradict each other. They cannot judge whether a measurement, a criterion or
a conclusion is scientifically sound.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

PROTOCOL_VERSION = "1.0.0"
MAX_MESSAGES = 25  # per kind, unless --all is given

# Columns defined by the protocol. Required columns must exist in every study.
SAMPLE_REQUIRED = ["sample_id", "target", "method", "synthesis_outcome"]
SAMPLE_OPTIONAL = ["parent_id", "date", "operator", "files", "notes"]
RUN_REQUIRED = ["experiment_id", "sample_id", "purpose", "execution_status", "measurement_validity"]
RUN_OPTIONAL = ["replicate_group", "sample_role", "instrument", "date", "operator", "files", "notes"]
DICTIONARY_REQUIRED = ["column", "meaning", "unit_ucum", "role"]

# The four labels that only the experimenter can give.
SYNTHESIS_OUTCOMES = {"target_formed", "partially_formed", "unintended_material",
                      "no_product", "not_attempted", "unknown"}
EXECUTION_STATUSES = {"completed", "aborted", "not_attempted"}
VALIDITIES = {"valid", "invalid", "uncertain", "unknown"}
PURPOSES = {"screening", "optimization", "control", "blank", "repeat",
            "validation", "stability", "other", "unknown"}
ROLES = {"material", "condition", "result", "other"}

# Optional labels that can also be derived from the numbers and a stated criterion.
# A column named after the prefix, or starting with prefix_, is read as such a label,
# for example stability_conversion and stability_selectivity_N2.
OPTIONAL_LABELS = {
    "activity": {"active", "inactive", "below_detection_limit", "not_assessed"},
    "stability": {"stable", "deactivating", "activating", "not_assessed"},
    "reproducibility": {"reproducible", "irreproducible", "not_assessed"},
}

BLANK = "BLANK"
NA = "NA"
NUMBER = re.compile(r"^[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?$")
CENSORED = re.compile(r"^[<>]\s*[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?$")
DECIMAL_COMMA = re.compile(r"^[<>]?\s*[-+]?\d+,\d+$")
ISO_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")


# ---------------------------------------------------------------------------
# Reading tables
# ---------------------------------------------------------------------------

class Table:
    """A table read from a CSV file or a worksheet, with its column names and rows."""

    def __init__(self, name: str, header: list[str], rows: list[list[str]]):
        self.name = name
        self.header = [h.strip() for h in header]
        self.rows = []
        for values in rows:
            values = [v.strip() for v in values] + [""] * (len(self.header) - len(values))
            if any(values):
                self.rows.append(dict(zip(self.header, values)))


def read_csv(path: Path) -> Table:
    text = path.read_text(encoding="utf-8-sig")
    first_line = text.splitlines()[0] if text else ""
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if not rows:
        return Table(path.name, [], [])
    return Table(path.name, rows[0], rows[1:])


SHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def column_index(reference: str) -> int:
    letters = "".join(ch for ch in reference if ch.isalpha())
    index = 0
    for ch in letters.upper():
        index = index * 26 + (ord(ch) - 64)
    return index - 1


def cell_text(cell: ET.Element, shared: list[str]) -> str:
    kind = cell.get("t")
    if kind == "inlineStr":
        return "".join(t.text or "" for t in cell.iter(SHEET_NS + "t"))
    value = cell.find(SHEET_NS + "v")
    if value is None or value.text is None:
        return ""
    if kind == "s":
        return shared[int(value.text)]
    if kind == "b":
        return "TRUE" if value.text == "1" else "FALSE"
    if kind in (None, "n"):
        number = float(value.text)
        return str(int(number)) if number.is_integer() and abs(number) < 1e15 else format(number, ".15g")
    return value.text


def read_workbook(path: Path) -> dict[str, list[list[str]]]:
    """Return every worksheet of an .xlsx file as a list of rows of strings."""
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall(SHEET_NS + "si"):
                shared.append("".join(t.text or "" for t in item.iter(SHEET_NS + "t")))
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        relations = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {rel.get("Id"): rel.get("Target") for rel in relations}
        sheets: dict[str, list[list[str]]] = {}
        for sheet in workbook.find(SHEET_NS + "sheets"):
            target = targets[sheet.get(REL_NS + "id")].lstrip("/")
            member = target if target.startswith("xl/") else "xl/" + target
            root = ET.fromstring(archive.read(member))
            grid: list[list[str]] = []
            for row in root.iter(SHEET_NS + "row"):
                values: dict[int, str] = {}
                for position, cell in enumerate(row.findall(SHEET_NS + "c")):
                    reference = cell.get("r")
                    values[column_index(reference) if reference else position] = cell_text(cell, shared)
                row_number = int(row.get("r", len(grid) + 1))
                while len(grid) < row_number - 1:
                    grid.append([])
                width = max(values) + 1 if values else 0
                grid.append([values.get(i, "") for i in range(width)])
            sheets[sheet.get("name").strip().lower()] = grid
    return sheets


def readme_from_sheet(grid: list[list[str]]) -> str:
    """Turn the two-column readme sheet (field, value) into README.md text."""
    lines: list[str] = []
    for row in grid[1:]:
        field = row[0].strip() if row else ""
        value = row[1].strip() if len(row) > 1 else ""
        if not field:
            continue
        if field.lower() == "study title":
            lines.insert(0, f"# {value or 'Untitled study'}\n")
        else:
            lines.append(f"## {field}\n\n{value}\n")
    return "\n".join(lines)


def load_study(path: Path) -> tuple[dict[str, Table], str | None, list[str]]:
    """Load the three tables and the README text from a folder or a workbook."""
    problems: list[str] = []
    tables: dict[str, Table] = {}
    readme: str | None = None
    if path.is_dir():
        for name in ("samples", "experiments", "data_dictionary"):
            file = path / f"{name}.csv"
            if file.exists():
                tables[name] = read_csv(file)
            else:
                problems.append(f"{name}.csv is missing from {path}")
        readme_file = path / "README.md"
        readme = readme_file.read_text(encoding="utf-8-sig") if readme_file.exists() else None
    elif path.suffix.lower() == ".xlsx":
        sheets = read_workbook(path)
        for name in ("samples", "experiments", "data_dictionary"):
            grid = sheets.get(name)
            if grid:
                tables[name] = Table(f"sheet '{name}'", grid[0], grid[1:])
            else:
                problems.append(f"the workbook has no sheet named '{name}'")
        if sheets.get("readme"):
            readme = readme_from_sheet(sheets["readme"])
    else:
        problems.append(f"{path} is neither a folder nor an .xlsx workbook")
    return tables, readme, problems


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def label_kind(column: str) -> str | None:
    for prefix in OPTIONAL_LABELS:
        if column == prefix or column.startswith(prefix + "_"):
            return prefix
    return None


def where(table: Table, index: int, key: str) -> str:
    row = table.rows[index]
    return f"{table.name} row {index + 2} ({row.get(key) or 'no ID'})"


def check_header(table: Table, required: list[str], report: Report) -> bool:
    duplicates = [c for c, n in Counter(table.header).items() if n > 1 and c]
    for column in duplicates:
        report.error(f"{table.name}: column '{column}' appears more than once")
    missing = [c for c in required if c not in table.header]
    for column in missing:
        report.error(f"{table.name}: required column '{column}' is missing")
    if "" in table.header:
        report.error(f"{table.name}: a column has no name")
    if not table.rows:
        report.error(f"{table.name}: the table has no rows")
    return not missing


def check_unique(table: Table, key: str, report: Report) -> set[str]:
    seen: set[str] = set()
    for index, row in enumerate(table.rows):
        value = row.get(key, "")
        if not value or value == NA:
            report.error(f"{where(table, index, key)}: {key} is empty")
        elif value in seen:
            report.error(f"{where(table, index, key)}: {key} '{value}' is used more than once")
        elif " " in value:
            report.warn(f"{where(table, index, key)}: {key} '{value}' contains a space, which is easily mistyped")
        seen.add(value)
    return seen


def check_samples(samples: Table, report: Report) -> dict[str, str]:
    """Return a map from sample ID to synthesis outcome."""
    if not check_header(samples, SAMPLE_REQUIRED, report):
        return {}
    ids = check_unique(samples, "sample_id", report)
    outcomes: dict[str, str] = {}
    for index, row in enumerate(samples.rows):
        here = where(samples, index, "sample_id")
        outcome = row.get("synthesis_outcome", "")
        parent = row.get("parent_id", "")
        for column in ("target", "method"):
            if not row.get(column):
                report.error(f"{here}: {column} is empty")
        if parent and parent != NA:
            if parent not in ids:
                report.error(f"{here}: parent_id '{parent}' is not a sample in {samples.name}")
            if outcome not in (NA, *SYNTHESIS_OUTCOMES):
                report.error(f"{here}: synthesis_outcome '{outcome}' is not allowed")
        elif outcome not in SYNTHESIS_OUTCOMES:
            report.error(f"{here}: synthesis_outcome '{outcome}' is not one of "
                         f"{', '.join(sorted(SYNTHESIS_OUTCOMES))}"
                         + (" (NA is only for samples derived from a parent)" if outcome == NA else ""))
        notes = row.get("notes", "")
        if outcome in ("partially_formed", "unintended_material", "no_product", "not_attempted") \
                and (not notes or notes == NA):
            report.error(f"{here}: synthesis_outcome '{outcome}' needs a note saying what formed "
                         "or why the attempt failed or was not made")
        outcomes[row.get("sample_id", "")] = outcome
    return outcomes


def check_experiments(runs: Table, outcomes: dict[str, str], report: Report) -> None:
    if not check_header(runs, RUN_REQUIRED, report):
        return
    check_unique(runs, "experiment_id", report)
    groups: Counter[str] = Counter()
    for index, row in enumerate(runs.rows):
        here = where(runs, index, "experiment_id")
        status = row.get("execution_status", "")
        validity = row.get("measurement_validity", "")
        purpose = row.get("purpose", "")
        notes = row.get("notes", "")

        sample_ids = [s.strip() for s in row.get("sample_id", "").split(";") if s.strip()]
        if not sample_ids:
            report.error(f"{here}: sample_id is empty; use BLANK for a run without a sample")
        for sample_id in sample_ids:
            if sample_id != BLANK and sample_id not in outcomes:
                report.error(f"{here}: sample '{sample_id}' is not in samples.csv")
            elif outcomes.get(sample_id) in ("no_product", "not_attempted") and status != "not_attempted":
                report.error(f"{here}: sample '{sample_id}' was never made "
                             f"({outcomes[sample_id]}), so the run cannot be {status or 'empty'}")
        if len(sample_ids) > 1 and not row.get("sample_role"):
            report.warn(f"{here}: several samples but no sample_role, for example 'upstream;downstream'")

        if purpose not in PURPOSES:
            report.error(f"{here}: purpose '{purpose}' is not one of {', '.join(sorted(PURPOSES))}")
        if status not in EXECUTION_STATUSES:
            report.error(f"{here}: execution_status '{status}' is not one of "
                         f"{', '.join(sorted(EXECUTION_STATUSES))}")
        if status == "not_attempted":
            if validity != NA:
                report.error(f"{here}: a run that was not attempted has measurement_validity NA")
        elif validity not in VALIDITIES and not (status == "aborted" and validity == NA):
            report.error(f"{here}: measurement_validity '{validity}' is not one of "
                         f"{', '.join(sorted(VALIDITIES))}")
        if (status in ("aborted", "not_attempted") or validity in ("invalid", "uncertain")) \
                and (not notes or notes == NA):
            report.error(f"{here}: '{status if status != 'completed' else validity}' needs a note "
                         "giving the reason")

        for column, value in row.items():
            kind = label_kind(column)
            if not kind:
                continue
            if value not in OPTIONAL_LABELS[kind] | {NA}:
                report.error(f"{here}: {column} '{value}' is not one of "
                             f"{', '.join(sorted(OPTIONAL_LABELS[kind]))} or NA")
            elif validity == "invalid" and value not in ("not_assessed", NA):
                report.error(f"{here}: the measurement is invalid, so {column} must be not_assessed, "
                             f"not '{value}'")
            elif status == "not_attempted" and value != NA:
                report.error(f"{here}: the run was not attempted, so {column} must be NA")

        group = row.get("replicate_group", "")
        if group and group != NA:
            groups[group] += 1
        date = row.get("date", "")
        if date and date != NA and not ISO_DATE.match(date):
            report.warn(f"{here}: date '{date}' is not written as YYYY-MM-DD"
                        + (" (it looks like an Excel date number; format the column as text)"
                           if date.isdigit() else ""))
    for group, count in groups.items():
        if count == 1:
            report.warn(f"{runs.name}: replicate_group '{group}' has only one run")


def check_dictionary(dictionary: Table, tables: list[Table], runs: Table | None, report: Report) -> None:
    if not check_header(dictionary, DICTIONARY_REQUIRED, report):
        return
    entries: dict[str, dict[str, str]] = {}
    for index, row in enumerate(dictionary.rows):
        here = where(dictionary, index, "column")
        name = row.get("column", "")
        if name in entries:
            report.error(f"{here}: column '{name}' is defined twice")
        entries[name] = row
        if not row.get("meaning") or "EDIT" in row.get("meaning", ""):
            report.error(f"{here}: give the meaning of '{name}', and for a label the criterion used")
        if row.get("role") not in ROLES:
            report.error(f"{here}: role '{row.get('role')}' is not one of {', '.join(sorted(ROLES))}")

    reserved = set(SAMPLE_REQUIRED + SAMPLE_OPTIONAL + RUN_REQUIRED + RUN_OPTIONAL)
    criteria = {"synthesis_outcome", "measurement_validity"}
    used: set[str] = set()
    for table in tables:
        for column in table.header:
            if not column:
                continue
            used.add(column)
            needs_entry = column not in reserved or column in criteria
            if not needs_entry:
                continue
            entry = entries.get(column)
            if entry is None:
                if column in criteria:
                    report.error(f"data_dictionary: add a row for '{column}' that states the criterion, "
                                 "for example how the phase was identified or which checks a valid run passes")
                else:
                    report.error(f"data_dictionary: column '{column}' of {table.name} is not defined")
                continue
            if column in criteria or label_kind(column):
                continue
            check_values(table, column, entry, report)
    for name in entries:
        if name and name not in used:
            report.warn(f"data_dictionary: '{name}' is defined but appears in no table")

    if runs is None:
        return
    results = [c for c in runs.header if entries.get(c, {}).get("role") == "result" and not label_kind(c)]
    for index, row in enumerate(runs.rows):
        if row.get("execution_status") == "not_attempted":
            for column in results:
                if row.get(column) not in (NA, ""):
                    report.error(f"{where(runs, index, 'experiment_id')}: the run was not attempted, "
                                 f"so result column '{column}' must be NA")


def check_values(table: Table, column: str, entry: dict[str, str], report: Report) -> None:
    unit = entry.get("unit_ucum", "")
    key = "sample_id" if "sample_id" in table.header and "experiment_id" not in table.header else "experiment_id"
    numeric_rows = 0
    for index, row in enumerate(table.rows):
        value = row.get(column, "")
        here = where(table, index, key)
        if value == "":
            report.error(f"{here}: '{column}' is empty; write NA if it was not measured or does not apply")
            continue
        if value == NA:
            continue
        if DECIMAL_COMMA.match(value):
            report.error(f"{here}: '{column}' = '{value}' uses a decimal comma; write it with a point")
        elif NUMBER.match(value) or CENSORED.match(value):
            numeric_rows += 1
        elif unit:
            report.error(f"{here}: '{column}' has unit '{unit}' but holds '{value}', which is not a number, "
                         "a value below a limit such as <0.5, or NA")
    if numeric_rows and not unit:
        report.error(f"data_dictionary: '{column}' holds numbers but has no unit_ucum "
                     "(use 1 for a dimensionless number)")


def check_readme(readme: str | None, report: Report) -> None:
    if readme is None:
        report.error("README is missing (README.md in a folder, or a sheet named 'readme' in a workbook)")
        return
    text = readme.lower()
    for words, topic in ((("chosen", "selection"), "how the samples were chosen"),
                         (("known problem", "limitation"), "known problems"),
                         (("licence", "license"), "the licence")):
        if not any(w in text for w in words):
            report.warn(f"README: no section on {topic} was found")


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def count_phrase(counter: Counter[str]) -> str:
    return ", ".join(f"{n} {k}" for k, n in counter.most_common())


def summarise(tables: dict[str, Table], study: Path) -> list[str]:
    lines: list[str] = []
    samples = tables.get("samples")
    runs = tables.get("experiments")
    dictionary = tables.get("data_dictionary")
    if samples and samples.rows:
        attempts = [r for r in samples.rows if not r.get("parent_id") or r.get("parent_id") == NA]
        derived = len(samples.rows) - len(attempts)
        outcome = Counter(r.get("synthesis_outcome", "") for r in attempts)
        lines.append(f"Synthesis attempts: {len(attempts)} ({count_phrase(outcome)})"
                     + (f"; derived samples: {derived}" if derived else ""))
    if runs and runs.rows:
        status = Counter(r.get("execution_status", "") for r in runs.rows)
        validity = Counter(r.get("measurement_validity", "") for r in runs.rows
                           if r.get("execution_status") != "not_attempted")
        purpose = Counter(r.get("purpose", "") for r in runs.rows)
        lines.append(f"Planned runs: {len(runs.rows)} ({count_phrase(status)}); "
                     f"measurements: {count_phrase(validity)}")
        lines.append(f"Purposes: {count_phrase(purpose)}")
        censored = sum(1 for t in (samples, runs) if t for r in t.rows for v in r.values() if CENSORED.match(v))
        if censored:
            lines.append(f"Values beyond a detection limit: {censored}")

        # Level 2 indicators: raw files, references and repeats.
        completed = [r for r in runs.rows if r.get("execution_status") == "completed"]
        with_files = [r for r in completed if r.get("files") not in ("", NA, None)]
        indicator = f"raw files listed for {len(with_files)} of {len(completed)} completed runs"
        if study.is_dir() and with_files:
            paths = [p.strip() for r in with_files for p in r["files"].split(";") if p.strip()]
            found = sum(1 for p in paths if (study / p).exists())
            indicator += f" ({found} of {len(paths)} files present)"
        references = sum(purpose[p] for p in ("blank", "control"))
        groups = {r.get("replicate_group") for r in runs.rows if r.get("replicate_group") not in ("", NA, None)}
        lines.append(f"Level 2 indicators: {indicator}; {references} blank or control runs; "
                     f"{len(groups)} replicate group(s)")
    if dictionary:
        roles = Counter(r.get("role", "") for r in dictionary.rows)
        lines.append(f"Columns defined: {len(dictionary.rows)} ({count_phrase(roles)})")
    return lines


def write_csv(tables: dict[str, Table], readme: str | None, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        with open(folder / f"{name}.csv", "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(table.header)
            for row in table.rows:
                writer.writerow([row.get(c, "") for c in table.header])
    if readme is not None:
        (folder / "README.md").write_text(readme, encoding="utf-8")


def validate(path: Path) -> tuple[Report, dict[str, Table], str | None]:
    report = Report()
    tables, readme, problems = load_study(path)
    for problem in problems:
        report.error(problem)
    outcomes: dict[str, str] = {}
    if "samples" in tables:
        outcomes = check_samples(tables["samples"], report)
    if "experiments" in tables:
        check_experiments(tables["experiments"], outcomes, report)
    if "data_dictionary" in tables:
        check_dictionary(tables["data_dictionary"],
                         [t for n, t in tables.items() if n != "data_dictionary"],
                         tables.get("experiments"), report)
    check_readme(readme, report)
    for name, column in (("samples", "synthesis_outcome"), ("experiments", "measurement_validity"),
                         ("experiments", "purpose")):
        table = tables.get(name)
        if table and table.rows:
            unknown = sum(1 for row in table.rows if row.get(column) == "unknown")
            if unknown:
                report.warn(f"{table.name}: {column} is unknown for {unknown} of {len(table.rows)} rows; "
                            "this is information that only the authors of the study can supply")
    return report, tables, readme


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("study", type=Path, help="study folder or .xlsx workbook")
    parser.add_argument("--write-csv", type=Path, metavar="FOLDER",
                        help="write the tables of a workbook as CSV files and README.md to FOLDER")
    parser.add_argument("--all", action="store_true",
                        help=f"print every message rather than the first {MAX_MESSAGES} of each kind")
    args = parser.parse_args()
    if not args.study.exists():
        print(f"ERROR: {args.study} does not exist", file=sys.stderr)
        return 2

    report, tables, readme = validate(args.study)
    print(f"Protocol for learning-ready catalysis data, version {PROTOCOL_VERSION}: {args.study}\n")
    for line in summarise(tables, args.study):
        print("  " + line)
    print()
    for label, messages in (("WARNING", report.warnings), ("ERROR  ", report.errors)):
        shown = messages if args.all else messages[:MAX_MESSAGES]
        for message in shown:
            print(f"{label} {message}")
        if len(messages) > len(shown):
            print(f"{label} ... and {len(messages) - len(shown)} more (use --all to list them)")
    if args.write_csv:
        write_csv(tables, readme, args.write_csv)
        print(f"\nWrote the tables to {args.write_csv}")
    if report.errors:
        print(f"\n{len(report.errors)} problem(s) must be fixed before the data meet Level 1.")
        return 1
    print("\nAll Level 1 checks passed." + (f" {len(report.warnings)} warning(s) to consider."
                                           if report.warnings else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
