# Can a real quotation support the wrong case status?

Pratyay Rajak · Research prototype · Updated 25 December 2026

## The failure

In the synthetic Hindi case REV_001_HI, the heading contains **दाखिल खारिज**,
a land-record proceeding. A later sentence states that the application is
rejected. At repository revision 4e1d604 the first occurrence of खारिज
triggered a rejection and the heading became the citation. The predicted
status happened to be correct. Changing only the decision to acceptance
exposed the error.

The revised extractor recognizes the compound as a proceeding, reads
individual sentences, and keeps the exact source text and page. It prefers
explicit current or final decisions. It defers to a reviewer when it cannot
resolve the outcome. The test suite includes paired changes of decision,
negation, previous orders, and a heading without any outcome.

## Development measurements

These results describe one local run on six synthetic PDFs, including one
translated pair. We used these documents during development. They cannot
estimate performance on unseen cases. The [scoring record](development_results.json)
contains each decision, field-level checks, and rule mismatches.

| Measure | Count | Interpretation |
| --- | ---: | --- |
| Correct fields | 50 / 66 | Includes seven correctly absent fields |
| Digital documents | 41 / 44 | Four documents |
| Scans | 9 / 22 | Two documents, with different source content |
| Correct status and annotated quote | 4 / 6 | Both scans were deferred |
| Quotes located on their OCR page | 48 / 48 | Checks text presence only |
| Correct value and annotated evidence | 34 / 59 | All labeled positive fields, including abstentions |
| Agreement across languages | 6 / 8 | One pair, excluding a field missing in both |
| Draft rule outcomes matching fixtures | 23 / 30 | Software diagnostics only |

**The benchmark gate fails.** Field accuracy falls below 80%, bilingual
agreement below 95%, and the draft rule outcomes include mismatches. The
thresholds have been retained. The test suite checks software behavior and
can pass even when this separate quality check fails.

## Interpretation and next experiment

All predicted quotations could be located. Some support only part of the
annotated answer, and a correct quotation can also reflect an OCR error.
Matching a reference passage is a strict proxy for evidential support.
Alternative valid passages can fail that proxy. The two scans differ from
the digital examples in both content and format, so the difference in scores
cannot establish the causal effect of OCR degradation.

For a held-out study, keep each case and its translations in the same split.
Annotate the operative decision, prior decisions and exact supporting spans
independently. Include cases where no decision is available. Compare
first-keyword extraction, sentence-based extraction and abstention at matched
coverage. Report accuracy on answered cases alongside coverage and review
disagreements. Use a second annotator to assess disputed passages.

## Scope and reproducibility

The [evaluation protocol](eval.md) documents the commands and metrics.
This run used Python 3.12, PyMuPDF 1.26.6, OpenCV 5.1.0 and Tesseract 5.5.0
with Hindi and English. The scoring path uses local OCR, deterministic
extraction and normalization. Model APIs, retrieval, Q&A and the web interface
were outside this measurement. No live IL-TUR scores are claimed.
