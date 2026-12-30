# When a page break changes a decision

**Engineering follow-up to the [December MSc report](msc-project-report-2026-12-28.md) · 30 December 2026**

## A minimal example

A document says “History” on page one. Page two starts with “The appeal is dismissed.”
Moving those words onto the same page used to change the answer from rejected to
unresolved. The same failure occurred with इतिहास and आवेदन खारिज किया जाता है।
The extractor reset a flag at each page boundary. A correct quote could therefore
describe the wrong event.

The revised matcher keeps section and short speaker cues across pages. An explicit
decision heading reopens extraction. A reason cannot be copied from another page.
A narrow same-page line join preserves original character offsets in the quote.
A terminal “with costs” or “without costs” can accompany a decision. Negation
and conflicting outcomes still trigger deferral.

## What changed

| Diagnostic | Earlier matcher (b0d9923) | Revised matcher |
| --- | ---: | ---: |
| Report sentences, expected behavior | 12/16 | 16/16 |
| Expected decisions with correct status, page and passage | 8/32 | 32/32 |
| Expected deferrals correctly withheld | 40/88 | 88/88 |
| Total constructed variants (preceding two rows) | 48/120 | 120/120 |

The 120 variants come from **eight source sentences**. Two languages, two subjects
and two outcomes are crossed with transformations such as page movement, contradictory
orders, changed speakers and word breaks. Costs examples are English only. An incomplete
word or a decision split across pages is labeled for review because this extractor
requires one intact source passage. These are design choices. A different review policy
could assign other labels. Several examples overlap the report.

A separate [eight-item probe](../scripts/status_probes.py) initially passed 4/8 after
the first repairs. Two reported decisions and a partial dismissal were accepted,
and “The petition succeeds” was missed. Adding guards for reported speech and partial
outcomes raised this to 7/8. The paraphrase still fails. These examples informed the
edits and are development data too. Counts measure regression behavior only. Treating
variants as independent observations would overstate precision.

## Reproduction

Use Python 3.11+ from the repository root. No API keys, OCR or model weights are needed.

~~~sh
python -m unittest discover -s tests/unit -p test_status_followup.py
python -m scripts.status_study > current.json
python -m scripts.status_probes > probes.json
# To rerun the earlier matcher, use a temporary isolated copy with the same script.
tmp=$(mktemp -d)
mkdir -p "$tmp/pipeline" "$tmp/scripts"
touch "$tmp/pipeline/__init__.py" "$tmp/scripts/__init__.py"
git show b0d9923e61920b700267e8b4617b181c7cd9da83:pipeline/status.py > "$tmp/pipeline/status.py"
cp scripts/status_study.py "$tmp/scripts/"
(cd "$tmp" && python -m scripts.status_study) > earlier.json
python -c 'import json,sys; print([(p,sum(x["passed"] for x in json.load(open(p,encoding="utf8")))) for p in sys.argv[1:]])' earlier.json current.json probes.json
~~~

Each JSON record contains the pages, target, evidence, prediction, page, quotation
and pass flag. The [original PDF evaluation](system_report.md) is a different task.
Its quality thresholds remain unchanged. The follow-up has no independently
adjudicated examples and cannot support a claim of court readiness.

## Next study

Start with 20 authorized, de-identified source cases to pilot the rubric. If access
and reviewer agreement permit, expand toward 200 distinct cases. Group translations,
appeals of the same matter, scans and perturbations under one case ID before splitting.
Reserve 20% of groups for a single final evaluation. Keep source documents private.

Two bilingual reviewers independently record the current ruling or unresolved status,
the speaker, earlier orders and every acceptable supporting span. Adjudicate disagreements
before seeing model output. Report initial agreement and retain disputed items.
Compare a keyword baseline, the frozen earlier matcher and the revised matcher.
Add a multilingual encoder only after freezing the split. Pair clean and degraded
copies of the same order. Ablate section tracking, speaker checks and line joins
separately. At matched coverage, report wrong determinate decisions, correct status
with acceptable evidence and review burden. Give paired 95% bootstrap intervals
by resampling case IDs, keeping all variants together. Report Hindi and English
separately. If intervals are wide, state that the difference remains uncertain.
