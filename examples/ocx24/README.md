# OCx24: alloy electrodes for CO2 electroreduction (record completed from a published dataset)

Protocol: learning-ready experimental catalysis data, version 1.0.0. The record meets the structure of Level 1, but it was completed from the published files rather than by the authors, so the labels that only the authors could give are `unknown`.

## Study

J. Abed et al., Open Catalyst Experiments 2024 (OCx24), arXiv:2411.11783 (2024). Alloy catalysts of 14 elements were made by chemical reduction (`uoft`) or spark ablation printing (`vsp`), annealed at 400 °C in H2:Ar, characterised by XRF and XRD, and tested as gas diffusion electrodes in a zero-gap electrolyser, for CO2 electroreduction at 50–300 mA cm⁻² and for hydrogen evolution at 50 mA cm⁻². OCx24 was produced for machine learning, with replicates, and is therefore far more complete than a typical published dataset. This makes it a demanding test of the protocol: what the record still cannot say is information that even a dataset designed for learning does not carry.

The source files are listed in [source/SOURCE.md](source/SOURCE.md), and [convert_ocx24.py](convert_ocx24.py) produces the three tables from them:

```console
python examples/ocx24/convert_ocx24.py examples/ocx24/source examples/ocx24
python tools/validate.py examples/ocx24
```

- `samples.csv` has one row for each of the 1,129 sample IDs that occur in the source, with the target composition as atomic fractions, the XRF composition of the wafer, its largest deviation from the target, and whether XRD found a target phase.
- `experiments.csv` has one row per tested electrode, reaction and current density: 442 electrodes with six runs each, 2,652 rows. The averages and standard deviations of the source are left out, since they follow from the rows. Electrodes of the same target from the same batch share a `replicate_group` (116 preparations with two or three electrodes); the first tested electrode of each preparation is labelled `screening` and the others `repeat`.

## Contact

Questions about the measurements: the authors of Abed et al. (2024). Questions about the conversion: the maintainers of this repository.

## How the samples were chosen

The paper describes the computational selection of candidate materials (its Section 4.1 and Appendix C.1) and states that electrochemical testing was performed "with priority given to samples that passed the prior filtering step", that is, the XRF and XRD characterisation. The files show the effect of this choice. XRD found a target phase for 139 of the 266 tested samples with XRD (52%), but for only 34 of the 312 untested samples with XRD (11%), whereas the deviation of the XRF composition from the target is similar in both groups (median 0.10 and 0.09 in atomic fraction). The tested electrodes were therefore selected on the outcome of the synthesis. A model of performance trained on them describes materials whose synthesis succeeded, and the 687 samples that were never tested hold the information about synthesis that such a model lacks.

## Known problems

The record makes five gaps visible. None of them is specific to OCx24; all are common in published experimental data.

1. **Synthesis outcomes are not recorded.** All 1,129 synthesis attempts are `unknown`. The authors applied a characterisation filter, so the outcome and its criterion exist in the laboratory, but the files do not say which samples passed, which failed, or why 687 samples were never tested.
2. **Sample identity is ambiguous.** The paper reports 572 synthesised samples and 441 tested electrodes. The files hold 1,129 distinct sample IDs and results for 442 electrodes: 150 IDs occur only in the synthesis parameters, and one tested electrode is absent from both the materials list and the synthesis parameters. The files do not show which IDs belong to the same physical preparation, for example a deposit on a silicon wafer for characterisation and its replica on the electrode.
3. **Zeros cannot be told apart from values below a detection limit.** Of the 2,210 CO2 reduction runs, 822 report a Faradaic efficiency to C2H4 of exactly 0, 69 to CO and 5 to H2. No detection limit is stated, so a model must treat these as exact zeros.
4. **Validity is not recorded.** No validity criterion is given, and every run is `unknown`. In 25 runs the gas-phase Faradaic efficiencies sum to more than 100%, so the liquid efficiency estimated by difference is negative, and one electrode has no cell voltage in any of its six runs. These runs carry a note.
5. **No blanks, controls or raw files** are included, so the Level 2 indicators are zero.

## Licence and citation

The source data are licensed under CC BY 4.0 (see source/SOURCE.md). The converted tables are released under CC BY 4.0 as well; they reorganise the source files, omit the averages and standard deviations, and add the columns `xrf_max_deviation`, `xrd_target_phase_found` and `tested`, which are computed from the source. Please cite Abed et al. (2024) for the data and this protocol for the format.
