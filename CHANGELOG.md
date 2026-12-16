# Changelog

A reporting protocol is only useful if its requirements are stable and the reason for each requirement is clear. Versions therefore follow `MAJOR.MINOR.PATCH`, where a major version changes how a record is interpreted (columns or labels added, removed or redefined), a minor version adds backward-compatible clarifications or tools, and a patch corrects typographical or purely editorial errors. Every change is listed together with its reason.

## v1.0.0 (16 December 2026)

- First version: the record of three tables and a README, the four labels that only the experimenter can give, the rules for numbers and detection limits, optional derived labels, and three levels of adoption with stable identifiers.
- Templates as CSV files and as an Excel workbook with drop-down lists, a validator and workbook builder that use only the Python standard library, a preliminary mapping onto CoreMeta4Cat, and two worked examples: an invented CO oxidation study, and the OCx24 dataset recorded in the protocol by a conversion script.
