# A missing space changed a decision

**Paired OCR diagnostic · 30 December 2026**  
[Per-example records](paired-ocr.csv) · [Runner](../scripts/paired_ocr.py) · [Text-only comparison](status-followup.md)

The source said “The appeal is not dismissed.” At 10 pixels the OCR output
was “ ‘The appeal isnot dismissed ”. The matcher at revision fbe1047 treated
that as a rejection. Its citation could still be found in the OCR output.
The matcher now defers on common fused negations. A second OCR run produced
the same text in every condition. Only this one prediction changed.

## What was measured

I used 24 English and 24 Hindi examples from the synthetic development suite.
Each language has 12 answerable cases and 12 that should go to review. The six
families are plain decisions, line wraps, history across pages, explicit resets,
reported speech and negation. Each example was evaluated as text and rendered
at three sizes, for 192 paired observations. Font size refers to the Pillow
font size argument in pixels. The experiment does not use real court scans.

The keyword comparator picks the first outcome cue across pages. The contextual
matcher uses section, speaker and sentence checks. A correct decision here means
a matching status label only. A correct deferral is counted separately. The
table shows results after adding the fused-negation guard.

| Input | Language | Keyword correct decisions / 12 | Keyword wrong answers | Context correct decisions / 12 | Context correct deferrals / 12 | Context missed decisions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Source text | English | 8 | 16 | 12 | 12 | 0 |
| Source text | Hindi | 8 | 16 | 12 | 12 | 0 |
| 32 px | English | 8 | 16 | 12 | 12 | 0 |
| 32 px | Hindi | 8 | 16 | 12 | 12 | 0 |
| 16 px | English | 8 | 16 | 12 | 12 | 0 |
| 16 px | Hindi | 8 | 16 | 12 | 12 | 0 |
| 10 px | English | 5 | 15 | 4 | 12 | 8 |
| 10 px | Hindi | 8 | 16 | 10 | 12 | 2 |

Wrong answers count all definite errors, including decisions issued where
deferral was expected. The revised contextual matcher issued no wrong answers
on these examples, but at 10 pixels it missed **10 of 24 answerable decisions**.
A system that abstains often can avoid errors while leaving substantial work
for reviewers. The keyword comparison is deliberately simple. These repeated
templates do not establish performance on new cases or a language advantage.
The guard was added after inspecting the error. No statistical independence
or held-out score is claimed.

## Reproduce

Use Python 3.11+, Pillow with libraqm, Tesseract with eng and hin trained data,
and Noto Sans Regular plus Noto Sans Devanagari Regular. Set NOTO_DIR to the
directory containing the two TTF files if needed. Set TESSDATA_PREFIX if using
a custom language directory.

~~~sh
python -m scripts.paired_ocr > paired.json
python -m unittest discover -s tests/unit -p test_status_followup.py
~~~

The run used Pillow 13.0.0 and Tesseract 5.5.0 with page segmentation mode 6.
For the earlier behavior use the same script with pipeline/status.py from
fbe104796b6a1c0e8c6e3f7af7fe2e05b1513b0f in an isolated copy. The CSV stores
the source and readout as ordered JSON arrays. Zero pixels denotes source text.
The following Git blob IDs identify the exact resources used. Rasterization may
vary across platforms.

| Resource | Blob ID |
| --- | --- |
| eng.traineddata | bbef4675053b5b468cdb477053e28b1c698ba08e |
| hin.traineddata from [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) | a8f0aaec09378115b12a2c6287c57695d082aea2 |
| NotoSans-Regular.ttf | 7e9c1696ae43d387278f5fae47a2590dd6f1b0f8 |
| NotoSansDevanagari-Regular.ttf | cb4957abcac15bb70cceabf9f049efd2bded4bf9 |
