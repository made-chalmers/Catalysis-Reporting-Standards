# Worked examples

Each folder holds a complete record under the protocol (`samples.csv`, `experiments.csv`, `data_dictionary.csv` and `README.md`) and passes the validator:

```console
python tools/validate.py examples/co-oxidation-invented
python tools/validate.py examples/ocx24
```

| Example | Kind | What it shows |
|---|---|---|
| [co-oxidation-invented](co-oxidation-invented) | Invented, completed as an author would | Every label in use: a failed and an unintended synthesis, a candidate that was never made, a blank, a control, a repeat, an invalid run kept with its numbers, a run that was not attempted, values below a detection limit, and a spent sample with its parent. Also given as `workbook.xlsx`. |
| [ocx24](ocx24) | Published high-throughput dataset (Abed et al., 2024), converted by script | That a large dataset produced for machine learning fits the format without loss, and what it still lacks: synthesis outcomes, a criterion for validity, detection limits, and an unambiguous sample identity. 687 of 1,129 synthesised samples were never tested, and the files show that testing favoured samples whose synthesis succeeded. |

A record completed by the authors of a study can use all four labels. A record completed from a publication or a public dataset marks as `unknown` whatever only the authors could supply, and the validator counts these entries, which shows directly how much an author record would add.
