#!/usr/bin/env python3
"""Convert the OCx24 experimental data into the three tables of the protocol.

Usage (from the repository root)
    python examples/ocx24/convert_ocx24.py examples/ocx24/source examples/ocx24

The source files are those of the fairchem repository at commit
08f94be882896e26b5875746e14845baa24759be (see source/SOURCE.md). Only the
Python standard library is used.

The record is completed from a published dataset rather than by its authors.
Labels that the source does not give are therefore 'unknown', and nothing is
inferred that the source does not state: a reuser who wants a synthesis
criterion can apply one to the XRF and XRD columns.
"""

from __future__ import annotations

import ast
import csv
import re
import sys
from pathlib import Path

ANNEALING = "annealed at 400 degC for 30 min in H2:Ar 5:95 (post-processing pp0)"
METHODS = {"uoft": f"chemical reduction (uoft); {ANNEALING}",
           "vsp": f"spark ablation printing (vsp); {ANNEALING}"}
CURRENT_DENSITIES = ["50.0", "100.0", "150.0", "200.0", "300.0"]
RESULTS = [("voltage", "cell_voltage_V"), ("fe_h2", "fe_H2_pct"), ("fe_co", "fe_CO_pct"),
           ("fe_ch4", "fe_CH4_pct"), ("fe_c2h4", "fe_C2H4_pct"), ("fe_gas_total", "fe_gas_total_pct"),
           ("fe_liquid", "fe_liquid_by_difference_pct")]


def read(path: Path) -> list[dict[str, str]]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    return list(csv.DictReader(text.splitlines()))


def composition(text: str) -> dict[str, float]:
    """Parse 'Ag-0.4-Pd-0.6' into {'Ag': 0.4, 'Pd': 0.6}."""
    parts = text.split("-")
    return {parts[i]: float(parts[i + 1]) for i in range(0, len(parts) - 1, 2)}


def from_id(sample_id: str) -> tuple[str, str, str]:
    """Return source, batch and target composition encoded in a sample ID."""
    match = re.match(r"^((uoft|vsp)\d+_\d{6})_(.+)_pp\d+_rep\d+$", sample_id)
    if not match:
        raise ValueError(f"unexpected sample ID {sample_id}")
    return match.group(2), match.group(1), match.group(3)


def iso_date(yymmdd: str) -> str:
    return f"20{yymmdd[0:2]}-{yymmdd[2:4]}-{yymmdd[4:6]}" if re.fullmatch(r"\d{6}", yymmdd) else "NA"


def number(text: str) -> str:
    text = text.strip()
    if not text or text.lower() == "nan":
        return "NA"
    value = float(text)
    return format(value, ".6g")


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    source, output = Path(sys.argv[1]), Path(sys.argv[2])
    materials = read(source / "materials_id-241113.csv")
    tests = read(source / "ExpDataDump_241113.csv")
    xrf = {r["sample id"]: r for r in read(source / "XRFDataDump-241113.csv")}
    xrd = {r["sample id"]: r for r in read(source / "XRDDataDump-241113.csv")}
    printing = {r["sample id"]: r for r in read(source / "vsp_synthesis_params.csv")}

    # Samples: every ID in the materials list, every printed sample in the synthesis
    # parameters, and every tested electrode, each once.
    samples: dict[str, dict[str, str]] = {}
    for row in materials:
        samples[row["sample id"]] = {"notes": ""}
    for sample_id in printing:
        samples.setdefault(sample_id, {"notes": "in vsp_synthesis_params.csv but not in materials_id-241113.csv"})
    tested = {r["sample id"] for r in tests if r["rep"] not in ("avg", "std")}
    for sample_id in sorted(tested):
        samples.setdefault(sample_id, {"notes": "tested, but not in materials_id-241113.csv"})

    elements = sorted({el for s in samples for el in composition(from_id(s)[2])})
    sample_header = (["sample_id", "target", "method", "synthesis_outcome", "parent_id", "date", "source", "batch"]
                     + [f"target_x_{el}" for el in elements]
                     + ["xrf_wafer_composition", "xrf_max_deviation", "xrd_target_phase_found", "tested", "notes"])
    sample_rows = []
    for sample_id, extra in sorted(samples.items()):
        route, batch, target = from_id(sample_id)
        fractions = composition(target)
        measured = xrf.get(sample_id, {}).get("xrf-wafer_formula", "")
        deviation = "NA"
        if measured:
            found = composition(measured)
            deviation = format(max(abs(found.get(el, 0.0) - fractions.get(el, 0.0))
                                   for el in set(found) | set(fractions)), ".3g")
        phase = "NA"
        if sample_id in xrd:
            phase = "yes" if ast.literal_eval(xrd[sample_id]["solutions_target_cifids"] or "[]") else "no"
        sample_rows.append([sample_id, target, METHODS[route], "unknown", "NA", iso_date(batch.split("_")[1]),
                            route, batch]
                           + [format(fractions.get(el, 0.0), "g") for el in elements]
                           + [measured or "NA", deviation, phase, "yes" if sample_id in tested else "no",
                              extra["notes"]])

    # Experiments: one row per electrode, reaction and current density. Averages and
    # standard deviations in the source are left out, since they follow from the rows.
    run_header = (["experiment_id", "sample_id", "purpose", "execution_status", "measurement_validity",
                   "replicate_group", "reaction", "current_density_mA_cm2"]
                  + [name for _, name in RESULTS] + ["notes"])
    # Electrodes of the same target from the same batch are replicates. The first tested
    # electrode of each group is the screening run and the others are repeats.
    electrodes: dict[str, list[str]] = {}
    for sample_id in sorted(tested, key=lambda s: int(s.rsplit("_rep", 1)[1])):
        electrodes.setdefault(re.sub(r"_rep\d+$", "", sample_id), []).append(sample_id)
    run_rows = []
    for row in tests:
        if row["rep"] in ("avg", "std"):
            continue
        sample_id = row["sample id"]
        base = re.sub(r"_rep\d+$", "", sample_id)
        group = electrodes[base]
        density = row["current density"]
        tag = f"{row['reaction']}_{int(float(density)):03d}"
        values = [number(row[column]) for column, _ in RESULTS]
        notes = []
        if values[0] == "NA":
            notes.append("cell voltage missing in the source")
        if values[-1] != "NA" and float(values[-1]) < 0:
            notes.append("gas Faradaic efficiencies sum to more than 100%")
        run_rows.append([f"{sample_id}_{tag}", sample_id, "screening" if sample_id == group[0] else "repeat",
                         "completed", "unknown", f"{base}_{tag}" if len(group) > 1 else "NA",
                         row["reaction"], format(float(density), "g")]
                        + values + ["; ".join(notes)])
    run_rows.sort(key=lambda r: r[0])

    output.mkdir(parents=True, exist_ok=True)
    for name, header, rows in (("samples", sample_header, sample_rows), ("experiments", run_header, run_rows)):
        with open(output / f"{name}.csv", "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(rows)

    dictionary = [
        ["synthesis_outcome", "not stated in the source, so every attempt is unknown; xrf_max_deviation and "
         "xrd_target_phase_found allow a reuser to apply a criterion", "", "result"],
        ["measurement_validity", "not stated in the source, so every run is unknown", "", "result"],
        ["source", "synthesis route code of the source: uoft (chemical reduction) or vsp (spark ablation printing)",
         "", "material"],
        ["batch", "synthesis batch: route, batch number and batch date", "", "material"],
    ]
    dictionary += [[f"target_x_{el}", f"target atomic fraction of {el} (nominal, from the sample ID)", "1",
                    "material"] for el in elements]
    dictionary += [
        ["xrf_wafer_composition", "composition measured by XRF on the wafer (source column xrf-wafer_formula)",
         "", "material"],
        ["xrf_max_deviation", "largest absolute difference between the XRF wafer composition and the target, "
         "over all elements, in atomic fraction; computed in this conversion", "1", "material"],
        ["xrd_target_phase_found", "yes when the source XRD phase analysis lists a solution with a target phase "
         "(solutions_target_cifids not empty), no otherwise, NA without XRD", "", "material"],
        ["tested", "yes when the sample has electrochemical results in the source; computed in this conversion",
         "", "other"],
        ["reaction", "CO2R: CO2 electroreduction; HER: hydrogen evolution", "", "condition"],
        ["current_density_mA_cm2", "applied total current density, geometric area", "mA/cm2", "condition"],
        ["cell_voltage_V", "full-cell voltage", "V", "result"],
        ["fe_H2_pct", "Faradaic efficiency to H2; no detection limit is stated, so a value of 0 cannot be told "
         "apart from a value below the limit", "%", "result"],
        ["fe_CO_pct", "Faradaic efficiency to CO; detection limit not stated", "%", "result"],
        ["fe_CH4_pct", "Faradaic efficiency to CH4; detection limit not stated", "%", "result"],
        ["fe_C2H4_pct", "Faradaic efficiency to C2H4; detection limit not stated", "%", "result"],
        ["fe_gas_total_pct", "sum of the gas-phase Faradaic efficiencies", "%", "result"],
        ["fe_liquid_by_difference_pct", "100 minus fe_gas_total_pct, as given in the source; liquid products "
         "were not measured", "%", "result"],
    ]
    with open(output / "data_dictionary.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["column", "meaning", "unit_ucum", "role"])
        writer.writerows(dictionary)
    print(f"Wrote {len(sample_rows)} samples and {len(run_rows)} runs to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
