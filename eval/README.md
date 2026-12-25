# Evaluation

Read the [protocol](../docs/eval.md) and [development report](../docs/system_report.md).

The included PDFs and labels are synthetic. Predictions run before the reference
JSON files are read. Run `python -m eval.run_eval` from the repository root.
The optional `--ci-gate` checks field accuracy, false presence, verbatim quotes,
paired agreement and draft rule outcomes. Current measurements miss several targets.
