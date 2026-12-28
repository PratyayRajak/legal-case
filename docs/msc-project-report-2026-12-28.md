# Bilingual Case-Brief and Rule-Check Engine for Indian Courts

**Evidence selection and human review in Hindi and English revenue orders**

Pratyay Rajak  
M.Sc. in Data Science, 2024–2026  
Indian Institute of Information Technology, Lucknow

**Retrospective MSc project report**  
28 December 2026

This report reconstructs the project from its source code and evaluation records. It includes a new analysis of a December development run and a separate set of sentence tests. It is a new account of the work, without university certification.

### Abstract

A system reading a Hindi order reported that an application had been rejected. The outcome was correct, and the quoted words were on the page. Yet the citation came from the name of the proceeding. The same heading could have appeared above an order granting the application. This failure motivates a practical question about automated case briefs. What evidence should a reader demand before accepting an extracted field?

The prototype extracts eleven fields, retains source passages and can leave the current status unresolved for review. Six synthetic documents supplied 66 field checks. Of the 48 values returned, all had quotations located in the extracted page text, 43 matched the expected value and 34 also matched the annotated evidence. Another 11 expected values were missing. These counts distinguish a quotation that can be found from one that passes a stricter support test.

Sixteen additional sentence tests exposed four failures. A line break hid an outcome, a witness’s quotation was taken as a decision and two routine references to costs suppressed valid outcomes. The results support targeted changes to sentence handling and evidence review. The documents were used during development, so the study cannot estimate performance in courts.

**Keywords**   Legal information extraction, Hindi, evidence attribution, abstention, human review

## 1. The same heading can precede opposite decisions

A case brief has to answer two questions together. What does the order say, and where can a reader check that answer? A page number helps with the second question only if the reader can tell which part of the page carries the decision.

Consider the Hindi expression दाखिल खारिज (dakhil kharij). In these examples it names a land-record mutation proceeding. The second word also occurs when an application is rejected. The distinction is easy to miss if extraction stops at the first familiar word. The following two constructed examples keep the heading fixed.

| Text element | Order A | Order B |
| --- | --- | --- |
| Heading | दाखिल खारिज | दाखिल खारिज |
| Operative text | आवेदन खारिज किया जाता है। | आवेदन स्वीकार किया जाता है। |
| English gloss | The application is rejected. | The application is allowed. |
| Correct status | Rejected | Allowed |

The earlier implementation described in the [development note](system_report.md) selected evidence from the heading. In Order A the resulting label conceals the error. Order B exposes it. A third test removes the final sentence altogether. A system that understands the role of the heading should now withhold a decision.

### Research questions

**1. Can the system recover the value and its evidence together?** I distinguish a literal match on the page, agreement with the reference value and overlap with a particular annotated passage. Each check answers a different question.

**2. What happens when the text is insufficient?** I count missing answers separately from incorrect answers. For the status field I also examine whether the output explicitly asks a person to review the record.

**3. Which small changes break the decision rule?** The final experiment changes the sentence boundary, the speaker or a qualifying phrase. The expected response can remain fixed even when the input changes.

The task is extraction from a supplied record. A reader still has to establish whether the document is complete, whether a later order exists and whether the passage applies to the matter being reviewed. The prototype offers no legal ruling.

## 2. What counts as evidence?

### Sentence function

Indian judgments contain factual accounts, submissions, earlier decisions and the court’s own reasoning. Nigam et al. (2025) study how to classify such rhetorical roles in Indian judgments. Their work motivates a narrower distinction here. A reference to a dismissal in the history of a case has a different function from a dismissal in the present order. The prototype uses hand-written cues for this distinction. It does not train or evaluate a model on LegalSeg.

### Quotation and support

Gao et al. (2023) evaluate citation quality alongside other properties of generated answers. The same separation is useful in a system that returns a short field instead of free text. Testing whether a quotation occurs on a page measures traceability. Determining whether it warrants a particular value requires an additional check. A copied heading can pass the first test perfectly.

For a document with an expected value, let V denote a value match, Q a successful quotation lookup and S a match to the annotated page and passage. The strict evidence test succeeds when V, Q and S all hold. Two limitations matter. First, an annotator may have selected one of several adequate passages. Second, the text used to verify Q may itself contain a recognition error. A human reader needs access to the page image to resolve either issue.

### Withholding an answer

Rajpurkar, Jia and Liang (2018) show how a question can have a plausible answer in view yet remain unanswerable from the supplied passage. In a court record, a past outcome may look like an answer to a question about current status. A blank output can be the appropriate response in that situation.

Selective prediction provides a way to describe the cost of withholding answers. Geifman and El-Yaniv (2019) study the relationship between risk and coverage for learned models. Here the choice is deterministic. I report how often the extractor answers and how many of those answers match the reference. The binary confidence indicator in the code cannot be interpreted as a calibrated probability.

The important distinction for a reviewer is between a field known to be absent and a field that the software failed to read. They can look identical in a short brief. The reference annotations let us count the difference in this study.

## 3. From a PDF to a reviewable brief

### Page text and source coordinates

The [page reader](../pipeline/ocr_engine.py) inspects embedded text and images. For pages classified as digital or mixed, it reads the embedded text with PyMuPDF. Image-only pages follow the optical character recognition (OCR) path using Tesseract with Hindi and English language data. A page number stays attached to the extracted text. A mixed page can contain relevant information in an image even when the embedded text looks usable.

The [field extractor](../pipeline/extractor.py) looks for identifying details, court information, parties, dates, the kind of proceeding, its status and a reason for rejection. It can convert Hindi digits before comparing a case number. The original quotation remains available alongside the normalised value. For quotation lookup, the implementation applies Unicode NFKC normalisation and collapses whitespace in both strings before testing containment.

### Choosing the operative sentence

The [status matcher](../pipeline/status.py) splits text at line breaks and selected sentence endings. It skips recognised history sections until an order heading appears. It masks the mutation expression for matching while keeping the original sentence for display. A candidate needs a reference to the case or application and a single recognised outcome. The matcher excludes a set of cues for negation, requests, history and other contexts.

Explicit final or current decisions outrank ordinary candidates. If equally strong candidates disagree, the matcher withholds the status. If they agree, it keeps the last of those candidates and returns its page and text. The field extractor can then mark an unresolved status for review. The design is inspectable, but a single exclusion word can suppress an otherwise decisive sentence.

### Rule checks and the evaluation boundary

The application has a separate rule engine. The supplied rules are drafts. The development runner can exercise them against expected outcomes, while the application uses active rules only. If there are no active rules, no legal compliance conclusion follows.

The measured path ends at local extraction, normalisation and development checks. It bypasses retrieval, personal-data masking, external language models and the web interface. A reader should therefore treat the results as evidence about these components alone. Whether the interface helps a person notice a wrong citation remains an open question.

## 4. Evaluation design

The [development set](https://github.com/PratyayRajak/legal-case/tree/769a8affc6b5caeae44eb5173634850217ca1ab8/eval/data/docs) contains four digital PDFs and two simulated scans. One English order and its Hindi counterpart form a translated pair. The remaining documents include mixed-language text and a case constructed to exercise the rule checks. The six PDFs were available during development. The translated pair shares content, and the eleven fields in each file share a document. Treating all 66 checks as independent trials would overstate the evidence.

### How the records are scored

The [evaluation runner](../eval/run_eval.py) checks that each PDF has a corresponding reference file. It produces predictions from the PDFs before loading the reference values. The [scorer](../eval/metrics.py) normalises text, uses approximate matching for names and compares structured values using the expected keys. A field counts as correct when both sides are absent. This convention makes overall accuracy useful for checking a complete form, but it can conceal missed positive values.

| Measure | Numerator | Denominator |
| --- | --- | --- |
| Field accuracy | Matching values or correct absences | All 66 fields |
| Positive-field coverage | Values returned for expected fields | 59 expected values |
| Value agreement when answered | Returned values matching the reference | 48 returned values |
| Quotation lookup | Returned values with verified quotations | 48 returned values |
| Strict evidence recovery | Right value and verified quote covering the specified span on the specified page | 59 expected values |

The last measure counts an unanswered positive field as a miss. The quotation check has no opportunity to inspect such a field. Reporting only the quotation rate would therefore reward a system that answers very few questions, provided the quotations it does return are easy to find.

### Two sources of results

Sections 5 and 6 analyse the [stored scoring record](development_results.json) dated 25 December 2026. The breakdowns are recomputed from the field rows. Section 7 reports a separate test run on 28 December that passes constructed strings directly to the status matcher. It isolates decision logic from PDF parsing. No fresh OCR run is claimed for this report.

## 5. Where the 59 expected values went

Seven of the 66 reference fields were empty, and the extractor left all seven empty. The other 59 fields are the useful starting point for understanding what a reader would actually receive. The four rows below exhaust those fields.

| Result for an expected value | Count | Share of 59 |
| --- | ---: | ---: |
| Correct value and annotated evidence | 34 | 57.6% |
| Correct value, annotated span check failed | 9 | 15.3% |
| Returned value differed from reference | 5 | 8.5% |
| No value returned | 11 | 18.6% |

The extractor returned 48 values, covering 81.4% of the expected fields. Of those answers, 43 of 48 matched the reference value (89.6%). All 48 passed quotation lookup. With the stricter span requirement, 34 of 48 answers passed (70.8%). Counting unanswered fields lowers that figure to 34 of 59 (57.6%). The different percentages describe the same records with different denominators.

### Differences between documents

| Document | Correct out of 11 | Returned | Strict matches / expected |
| --- | ---: | ---: | ---: |
| REV_001_EN | 10 | 10 | 7 / 10 |
| REV_001_HI | 11 | 10 | 9 / 10 |
| REV_002_MIXED | 10 | 10 | 5 / 10 |
| REV_003_SCAN_GOOD | 6 | 6 | 3 / 10 |
| REV_004_SCAN_POOR | 3 | 2 | 1 / 9 |
| REV_005_RULE_INCONSISTENT | 10 | 10 | 9 / 10 |
| Total | 50 / 66 | 48 | 34 / 59 |

The mixed-language order is particularly informative. Ten of its eleven field checks passed, yet only five of its ten expected values passed the strict evidence check. A person reading the brief would benefit from seeing the passage for each field, especially where one label can be inferred from several expressions.

All 11 omissions came from the two scans. Both scans also contain different text from the digital documents. The observed difference of 41/44 correct digital fields versus 9/22 scanned fields cannot isolate the effect of scanning.

## 6. Reading the errors field by field

Across the six documents, each field has six opportunities to agree with the reference. The table separates the number of actual values expected from the number of values supplied. Correct absences are included only in the third numeric column.

| Field | Expected | Returned | Correct / 6 | Strict matches |
| --- | ---: | ---: | ---: | ---: |
| Case number | 6 | 5 | 4 | 4 |
| Court name | 6 | 6 | 2 | 1 |
| Court level | 6 | 6 | 6 | 6 |
| Case type | 6 | 5 | 5 | 2 |
| Proceeding type | 6 | 5 | 5 | 2 |
| Petitioners | 6 | 5 | 5 | 5 |
| Respondents | 6 | 4 | 4 | 4 |
| Filing date | 6 | 4 | 4 | 3 |
| Next hearing date | 3 | 2 | 5 | 1 |
| Current status | 6 | 4 | 4 | 4 |
| Rejection reason | 2 | 2 | 6 | 2 |

### A name can fail for more than one reason

Four of the five returned values that failed comparison were court names. In the English example the reference abbreviates the office as “SDM Sadar District Lucknow”. The prediction expands the office name and includes punctuation. A score alone cannot settle whether two strings denote the same office. I would have a reviewer examine the four pairs before changing the matcher. A looser comparison could also merge distinct offices.

Six of the nine correct values that missed the annotated passage were case types or proceeding types. A label such as “revenue” can be correct even when its justification lies elsewhere in the order. Accepting several independently annotated passages per field would let us measure how much of the gap comes from annotation choice.

### What the review flag missed

Only two of the 16 incorrect field checks carried an explicit review flag. Both were unresolved statuses. The other 14 consisted of nine omissions and five value mismatches. The flag is useful for the narrow status decision. Treating its absence as reassurance about the entire brief would leave most recorded problems unexamined.

## 7. Sixteen sentence tests

A separate run on 28 December 2026 tested 16 constructed inputs to the status function. Each input represents page 1. In the table, ↵ means a newline and “defer” means that the function returned no status. Expected labels express the intended behaviour of this diagnostic. They have not been adjudicated by legal experts. The cases were chosen after inspecting the rules.

| Input text | Expected | Observed |
| --- | --- | --- |
| दाखिल खारिज | defer | defer |
| दाखिल खारिज ↵ आवेदन खारिज किया जाता है। | rejected | rejected |
| दाखिल खारिज ↵ आवेदन स्वीकार किया जाता है। | allowed | allowed |
| आवेदन खारिज नहीं किया जाता है। | defer | defer |
| The appeal is dismissed. | rejected | rejected |
| The appeal is not dismissed. | defer | defer |
| The appeal is allowed. | allowed | allowed |
| The appeal is ↵ allowed. | allowed | defer |
| The appeal is dismissed. The appeal is allowed. | defer | defer |
| The appeal is dismissed. Final order: The appeal is allowed. | allowed | allowed |
| History ↵ The appeal is dismissed. | defer | defer |
| Background ↵ The appeal is dismissed. ↵ Order ↵ The appeal is allowed. | allowed | allowed |
| The witness said “the appeal is dismissed”. | defer | rejected |
| The appeal is allowed without costs. | allowed | defer |
| The appeal is dismissed with costs. | rejected | defer |
| The appeal is pending. | pending | pending |

### What changed the result?

Twelve outcomes matched the intended response. In row 8, the line break separated the case reference from the outcome. In row 13, the matcher attributed a quoted statement to the court. The last two errors arose because the exclusion list discarded sentences about costs even when they also contained an explicit ruling.

The quoted statement is the more concerning failure. It produces a definite answer with text that a reader can locate. A check that only searches for the quoted words would pass. A next test should keep the outcome words fixed and vary who says them, including a witness, counsel, a lower court and the court issuing the order.

## 8. Implications for human review

### Reading the remaining checks

The Hindi and English versions of the same case agreed on six of eight compared fields. The comparison excludes fields for which neither version supplied a value. Agreement on one translated pair cannot establish bilingual consistency. Two systems could also agree on the same error. The current-status check is more specific. All four digital cases returned the reference status with the expected passage, while both scans produced a deferral. The four correct answers cover only four of six status decisions.

The rule engine matched 23 of 30 expected development outcomes. Two checks on the clearer scan returned “cannot evaluate” where a pass was expected. All five on the poorer scan were recorded as unevaluated. A missing rule result is operationally different from a finding that a rule was violated. The interface should preserve that distinction.

Field accuracy was 50/66 (75.8%), below the project target of 80%. The translated pair scored 75%, below the 95% target. The draft checks also missed their target. A perfect quotation lookup rate did not compensate for these failures. The project’s quality gate therefore remains unmet.

### A study that could test the reviewer’s role

The example of a witness quoting a decision suggests a simple experiment. Give one group of reviewers the proposed status and quotation immediately. Ask another group to mark the operative sentence before seeing the proposed status. Randomise the protocol by reviewer and balance the document sets by language, scan quality and type of error. Each reviewer should see a given case only once. A separate pair of annotators should establish the reference decision and record disputed interpretations.

The primary outcome would be the share of initially wrong suggestions that survive review. Record time per case, correct answers changed to wrong ones and unresolved cases as well. A protocol that takes twice as long may leave more cases unread under the same time budget. A comparison at a fixed total review time would expose that trade-off. This study has not been run.

### Conclusion

The most useful test in this project was changing a decision while leaving its heading alone. It separated recognition of a familiar expression from identification of the decision. The sentence tests show where that distinction still breaks down. The next version should preserve sentence continuity across layout breaks, identify the speaker of quoted text and treat references to costs in their local context.

## 9. Reproduction and sources

### Project records

The analysis uses [repository revision 769a8aff](https://github.com/PratyayRajak/legal-case/tree/769a8affc6b5caeae44eb5173634850217ca1ab8). The [run record](development_results.json) identifies the run as run_20261225_175123_166399. The project documents Python 3.12, PyMuPDF 1.26.6, OpenCV 5.1.0 and Tesseract 5.5.0 with English and Hindi data. Follow the [evaluation instructions](eval.md) to rebuild the software environment. Run the following commands from the repository root after setup.

```bash
python -m pytest -q tests
python -m eval.run_eval
python -m eval.run_eval --ci-gate
```

The last command is expected to report a failed quality gate for the recorded measurements. To reconstruct the four rows in Section 5 and repeat a sentence check without OCR, use the following Python fragment. Replace the sample string with each row in Section 7, substituting a newline for each spaced ↵ marker.

```python
from collections import Counter
from pathlib import Path
import json
from pipeline.status import extract_status

run = json.loads(Path("docs/development_results.json").read_text("utf-8"))
rows = [r for r in run["field_scores"] if r["expected_present"]]
print(Counter((r["found"], r["correct"], r["annotated_evidence"])
              for r in rows))
text = "The appeal is\nallowed."
print(extract_status({1: text})["current_status"]["value"] or "defer")
```

### References

Gao, Tianyu, Howard Yen, Jiatong Yu and Danqi Chen. 2023. [Enabling Large Language Models to Generate Text with Citations](https://aclanthology.org/2023.emnlp-main.398/). EMNLP.

Geifman, Yonatan and Ran El-Yaniv. 2019. [SelectiveNet: A Deep Neural Network with an Integrated Reject Option](https://proceedings.mlr.press/v97/geifman19a.html). ICML, 2151–2159.

Nigam, Shubham Kumar, Tanmay Dubey, Govind Sharma, Noel Shallum, Kripabandhu Ghosh and Arnab Bhattacharya. 2025. [LegalSeg: Unlocking the Structure of Indian Legal Judgments Through Rhetorical Role Classification](https://aclanthology.org/2025.findings-naacl.63/). Findings of NAACL, 1129–1144.

Rajpurkar, Pranav, Robin Jia and Percy Liang. 2018. [Know What You Don’t Know: Unanswerable Questions for SQuAD](https://aclanthology.org/P18-2124/). ACL.
