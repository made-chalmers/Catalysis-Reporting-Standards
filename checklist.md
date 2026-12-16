# A reporting protocol for learning-ready experimental catalysis data (version 1.0.0)

Experimental catalysis data are difficult to learn from, less because measurements are scarce than because of what a published record leaves out. A paper typically reports the most relevant catalysts and a summary of the conditions, while failed syntheses, inactive samples, blanks, repeats, invalid runs and the reasons behind each experiment remain in the laboratory. A model trained on such a record sees only one side of every boundary, cannot tell a catalyst that failed from a measurement that failed, and has no way of knowing how the samples were chosen. None of this can be repaired later by better models, because the information was never written down.

The protocol below asks for this information in the simplest form that still makes it usable. A study is recorded in three tables and a short README, which any group can keep in a spreadsheet and deposit in a public repository. Its central requirement is that **every synthesis attempt and every planned run of the study is listed, including those that did not work**, and that each row carries four labels that only the experimenter can give. Everything else that a model needs, such as whether a catalyst was active or stable, follows from the numbers and a stated criterion, and is therefore not asked for as a separate label.

## The record

| File | One row per | Holds |
|---|---|---|
| `samples.csv` | synthesis attempt, including failed attempts and candidates that were considered but not made; also derived material, such as a spent catalyst, that was kept or characterised | sample ID, intended material, method, synthesis outcome, and any composition or synthesis columns you add |
| `experiments.csv` | planned run, including blanks, controls, repeats, invalid runs and runs that were not carried out | run ID, sample ID, purpose, execution status, measurement validity, and one column per condition and per result |
| `data_dictionary.csv` | column that you added | meaning, unit, and role (`material`, `condition`, `result` or `other`); for a label, the criterion used |
| `README.md` | study | what the study is, how the samples were chosen, known problems, licence and how to cite |

Templates for all four, and an Excel workbook that combines them with drop-down lists, are in [templates](templates). Quick tests made only to plan the actual measurements do not have to be listed; the README says so in a sentence. Runs that belong to the study are not silently dropped.

## Four labels that only the experimenter can give

| Column | Question it answers | Allowed values | A note is required for |
|---|---|---|---|
| `synthesis_outcome` (samples) | Did the synthesis make what was intended? | `target_formed`, `partially_formed`, `unintended_material`, `no_product`, `not_attempted`, `unknown`; `NA` for derived samples | `partially_formed`, `unintended_material` (what formed instead), `no_product`, `not_attempted` (why) |
| `purpose` (experiments) | Why was this run made? | `screening`, `optimization`, `control`, `blank`, `repeat`, `validation`, `stability`, `other`, `unknown` | — |
| `execution_status` (experiments) | Was the planned run carried out? | `completed`, `aborted`, `not_attempted` | `aborted`, `not_attempted` (why) |
| `measurement_validity` (experiments) | Can the measurement be trusted? | `valid`, `invalid`, `uncertain`, `unknown`; `NA` for runs not attempted | `invalid`, `uncertain` (the fault found) |

The criteria behind `synthesis_outcome` and `measurement_validity`, for example "phase identification by XRD of the tested batch" and "carbon balance within 97–103% and no leak at the post-run leak test", are stated once, in the data dictionary, rather than in every row. An invalid run keeps its numbers, since the label already tells a reuser not to use them for a performance model, and the run remains useful for learning which observations indicate a fault. The value `unknown` is for information that is not available, which is common when a record is completed from a publication rather than by its authors.

## Numbers

1. **One column per quantity, one number per cell.** Conditions and results go in the same row as the run they belong to, including the numbers behind every figure. Column names such as `T_K`, `conv_CO_pct` or `rate_mol_gPd_s` help a reader, but the unit is given in the data dictionary, as a UCUM code (`K`, `bar`, `mL/min`, `%`, `1` for dimensionless).
2. **A value below a detection limit is written as `<` followed by the limit**, for example `<0.5`, never as 0 or as an empty cell. A value above an upper limit is written with `>`. The data dictionary states how the limit was determined.
3. **No empty cells.** `NA` means not measured or not applicable. Decimal points, not decimal commas.
4. **Repeats are separate rows** that share a `replicate_group`. The individual values are reported, not only their average, so the replication level (same batch, new batch, other instrument) follows from the rows themselves.

## What follows from the numbers is not labelled

Labels such as active, stable or reproducible depend on a threshold and an observation window, and a reuser may need a different one. The protocol therefore asks for the numbers and leaves these labels optional. Where a study uses them, they are added as columns named `activity`, `stability` or `reproducibility`, or with a suffix such as `stability_conversion` and `stability_selectivity_N2` when stability is judged separately for different quantities, and the data dictionary states the criterion. The allowed values are `active`, `inactive`, `below_detection_limit`, `not_assessed`; `stable`, `deactivating`, `activating`, `not_assessed`; and `reproducible`, `irreproducible`, `not_assessed`. A label on an invalid run is `not_assessed`, so that an invalid measurement can never be read as an inactive catalyst.

## Reserved columns and values

| Table | Required | Optional |
|---|---|---|
| samples | `sample_id`, `target`, `method`, `synthesis_outcome` | `parent_id`, `date`, `operator`, `files`, `notes` |
| experiments | `experiment_id`, `sample_id`, `purpose`, `execution_status`, `measurement_validity` | `replicate_group`, `sample_role`, `instrument`, `date`, `operator`, `files`, `notes` |
| data_dictionary | `column`, `meaning`, `unit_ucum`, `role` | — |

`BLANK` in `sample_id` marks a run without a sample. A run with several catalysts, such as a dual bed or a physical mixture, lists their IDs separated by `;` and gives their roles in the same order in `sample_role`, for example `upstream;downstream`. `files` holds paths to raw or characterisation files, separated by `;`. Dates are written as YYYY-MM-DD. Any other column may be added, provided it is defined in the data dictionary.

## Three levels

The format is the same at every level; the levels differ in what the record contains. Authors state the level reached in the data availability statement of the paper, together with the summary line printed by the validator.

### Level 1. Deposit

| Identifier | Item |
|---|---|
| `every_attempt` | Every synthesis attempt is a row in `samples.csv` with its outcome, including attempts that failed and candidates that were considered but not made. |
| `every_run` | Every planned run is a row in `experiments.csv` with its purpose, execution status and validity, including blanks, controls, repeats, invalid runs and runs that were not carried out. |
| `one_sample_id` | Each sample has one ID that never changes, used in the paper, the Supporting Information and every file name. |
| `numbers_in_columns` | Conditions and results are numbers in columns, including the numbers behind every figure. |
| `columns_defined` | Every added column is defined in the data dictionary with its unit and role, and the criteria for the labels are stated. |
| `limits_and_gaps` | Values below a detection limit are written as `<limit`; no cell is empty. |
| `readme` | The README states how the samples were chosen, the known problems, the licence and how to cite. |
| `validated_and_deposited` | The files pass `validate.py` and are deposited under a versioned DOI that the paper cites. |

### Level 2. Structure

| Identifier | Item |
|---|---|
| `raw_files` | Each completed run, and the characterisation of each sample, links to its raw instrument file and an open export. |
| `references_and_repeats` | Blanks, controls or a benchmark catalyst, and repeats, are included, and repeats share a `replicate_group`. |
| `sample_history` | Pretreatment is given as condition columns; activated or spent material that was kept or characterised has its own row with `parent_id`. |
| `analysis_script` | A script regenerates the result columns from the raw files. |

### Level 3. Automate

| Identifier | Item |
|---|---|
| `captured_at_acquisition` | Rows and raw files are written by the instrument software or electronic notebook when the data are acquired, and validated in the same workflow. |

A carefully kept Level 2 record can be more useful than an automated Level 3 record, and automation does not by itself make data learning-ready. A complete record makes the limitations of a dataset visible; it does not remove them, and the validator checks structure and consistency, not whether a measurement or a criterion is scientifically sound.
