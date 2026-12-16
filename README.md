# A reporting protocol for learning-ready experimental catalysis data

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25282522.svg)](https://doi.org/10.5281/zenodo.25282522)

Machine learning has changed how computed data are used in catalysis, but experimental data have proved much harder to use in the same way. Part of the reason is that measurements are slow and expensive. The more serious part is what a published record leaves out: failed syntheses, inactive samples, blanks, repeats, invalid runs and the reason each experiment was made usually stay in the laboratory. FAIR infrastructure now makes catalysis data findable and reusable, but a well-documented set of successful catalysts still cannot show a model where activity ends, whether a poor result reflects the catalyst or the measurement, or how the samples were selected.

To this end, this repository provides a reporting protocol that is deliberately small. A study is recorded in three tables and a README: one row per synthesis attempt, one row per planned run, and one row per column that defines its meaning and unit. Every attempt and every planned run is listed, including those that did not work, and each carries four labels that only the experimenter can give: whether the synthesis made what was intended, why the run was made, whether it was carried out, and whether the measurement can be trusted. In practice, a group can complete such a record for a single paper in a spreadsheet, with no new infrastructure, and the same record serves the group's own analysis from the first study onwards.

## Repository contents

- [checklist.md](checklist.md) gives the protocol (version 1.0.0): the record, the four labels, the rules for numbers, and the three levels of adoption with stable identifiers.
- [templates](templates) holds empty `samples.csv`, `experiments.csv` and `data_dictionary.csv` files, a README template, and `workbook.xlsx`, which combines all four with drop-down lists for every label.
- [tools/validate.py](tools/validate.py) checks a study folder or a filled-in workbook, prints a summary for the data availability statement, and exports a workbook as CSV files for deposit.
- [tools/make_workbook.py](tools/make_workbook.py) builds a workbook from a study folder.
- [examples](examples) contains worked records; see the README in that folder.
- [mappings](mappings) relates the protocol fields to CoreMeta4Cat.

## Using the protocol

Fill in `templates/workbook.xlsx`, or the three CSV templates, while the study is running rather than at the end, since the reason for an experiment or the cause of a failed run is easiest to record when it happens. Then check the record and write the files for deposit:

```console
python tools/validate.py my_workbook.xlsx --write-csv my_study
```

Python 3.9 or newer is sufficient, and no packages need to be installed. The validator reports every problem in plain terms, for example a run on a sample that is not in the samples table, a number without a unit, an invalid run labelled as inactive, or an empty cell where `NA` or `<0.5` was meant. It then prints a summary such as

```text
Synthesis attempts: 6 (3 target_formed, 1 unintended_material, 1 no_product, 1 not_attempted); derived samples: 1
Planned runs: 7 (6 completed, 1 not_attempted); measurements: 5 valid, 1 invalid
```

which, together with the level reached, belongs in the data availability statement of the paper. Deposit the folder in a repository that issues a versioned DOI, such as Zenodo, or upload it to NOMAD.

The validator checks structure and internal consistency only. It cannot judge whether a measurement, a validity criterion or a conclusion is scientifically sound, which remains a matter for the authors and their reviewers.

## Citation and licence

Please cite this repository using [CITATION.cff](CITATION.cff). Every release is archived on Zenodo, and doi:[10.5281/zenodo.25282522](https://doi.org/10.5281/zenodo.25282522) always resolves to the latest version; the associated article is in preparation. The protocol text, templates, examples and code are licensed under CC BY 4.0 (see [LICENSE](LICENSE)). The OCx24 files in [examples/ocx24/source](examples/ocx24/source) are unchanged copies of the data of Abed et al., Open Catalyst Experiments 2024 (OCx24), arXiv:2411.11783 (2024), redistributed under their own CC BY 4.0 licence; their origin is recorded in [SOURCE.md](examples/ocx24/source/SOURCE.md), and work that uses them should cite that paper. Changes between versions, and the reason for each, are listed in [CHANGELOG.md](CHANGELOG.md).
