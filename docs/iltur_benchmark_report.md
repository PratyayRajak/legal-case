# Party extraction evaluation

The previous 25-record report is withdrawn as evidence for extraction quality.
It tested selected substrings, including a deliberately absent phrase. That
experiment could not measure generated hallucinations or party extraction.

The revised script compares extracted names with labeled APP and RESP spans.
It calculates distinct normalized (role, name) sets per document and sums
true positives, false positives and false negatives across cases. Repeated
mentions count once. This custom diagnostic differs from full span-level NER.

## Offline check

```bash
python -m scripts.benchmark_iltur --offline
```

The two built-in synthetic examples use unlabelled party captions. The
current role-header extractor missed all four names. The offline result
therefore has zero recall and F1, with undefined precision. This data is
for testing the scorer.

## Live evaluation

Use an authorized local Hugging Face configuration with access to the
[IL-TUR dataset](https://huggingface.co/datasets/Exploration-Lab/IL-TUR).
Set HF_TOKEN in your local environment. Never commit credentials.

```bash
python -m pip install -e ".[iltur]"
python -m scripts.benchmark_iltur --samples 35 --out eval/reports/lner-fold1.json
```

This reads L-NER fold 1. An inaccessible or empty split stops the run.
No live results are included with this revision.
