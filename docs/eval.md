# Evaluation protocol

Start in the project root after [installation](../README.md). Configure the
local environment using the supplied example. Install the Hindi and English
Tesseract data packs. For these synthetic examples the evaluation runs
entirely locally.

```bash
python -m pytest -q tests
python -m eval.run_eval
python -m scripts.run_advanced_benchmarks
python -m scripts.benchmark_iltur --offline
python -m eval.run_eval --ci-gate
```

The last command returns a nonzero exit status when the quality thresholds
are missed. See the [development results](system_report.md) for the current
measurements. Keep generated reports private when using any sensitive records.
They can include source excerpts, names and expected values.

## Data flow

The six committed PDF files in `eval/data/docs` are synthetic. Each PDF
has one JSON reference of the same stem in `eval/data/labels`. Use
`--docs-dir`, `--labels-dir` and `--reports-dir` for a separate dataset.
The runner rejects missing pairs, empty inputs and missing OCR languages.
It computes all predictions from the PDFs before opening any reference JSON.
It uses the same local OCR, canonical field extractor and normalizer classes
as the application. This is a component evaluation. It bypasses the UI,
PII masking, retrieval and model calls. The results include page citations
and may contain personal information.

The label mutation test changes the expected status while holding the PDF
fixed. The observed prediction must remain unchanged and the score must
change. Draft rules are restricted to explicit development checks outside
production. The application evaluates active rules only.

## Reading the metrics

- Field accuracy counts all annotated fields. Both sides absent counts as a
  match. Names use the project's fuzzy comparison. Structured values require
  the annotated canonical keys. Text comparison normalizes Unicode and whitespace.
- False presence counts predicted values for absent fields, divided by all
  annotated fields. It misses wrong values for fields that are present.
- Verbatim rate checks whether each predicted quote appears on the cited OCR
  page. It cannot establish that the quote supports the answer.
- Annotated evidence requires the correct value and a verified quote on the
  annotated page covering the specified reference span. The denominator
  includes every positive field with an annotated page and snippet.
- Paired agreement compares canonical fields in Hindi and English. Joint
  abstentions are excluded. An empty comparison cannot pass the gate.
- Rule accuracy compares expected outcomes to the engine's output. A missing
  rule is recorded as not evaluated. The fixtures contain development rules.
- The CLI writes a JSON report into a unique run directory. In addition to
  the field and rule checks, it records counts, disagreements and statuses.

## Additional diagnostics

The OCR experiment runs Tesseract on 15 transformed versions of one synthetic
English page. Character error rate divides edit distance by reference length
after whitespace normalization. Image PSNR is a separate measurement. Three
of the four bilingual checks test normalization alone. Only the status pair
compares rule outputs. The Z3 examples check their own formulas and cannot
establish the correctness of statutory rules or the extraction pipeline.

See [party extraction](iltur_benchmark_report.md) for the optional live dataset.
