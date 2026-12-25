"""Evaluation runner for Indian Court Brief Engine.

Executes pipeline extraction on all documents in eval/data/docs,
compares predictions against eval/data/labels, computes metrics,
evaluates rules, conducts the cross-language consistency test,
generates a detailed report in eval/reports/<run_id>, and enforces
the CI quality gate.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eval.metrics import (
    CrossLanguageEvalResult,
    EvaluationReport,
    FieldEvalResult,
    RuleEvalResult,
    compute_metrics,
    evaluate_field,
)
from pipeline.extractor import CanonicalFieldExtractor, verify_citation_in_page
from pipeline.interfaces.ocr import PageType
from pipeline.normalizer import CanonicalNormalizer
from pipeline.ocr_engine import HybridCourtOCREngine
from rules.engine import RulesEngine


def predict_document(pdf_path: Path) -> dict[str, Any]:
    """Run local OCR, extraction and normalization. No labels or remote calls."""
    engine = HybridCourtOCREngine()
    result = engine.process_document(str(pdf_path), pdf_path.stem)
    if any(p.page_type == PageType.scanned for p in result.page_results):
        import pytesseract

        missing = set(engine.languages.split("+")) - set(pytesseract.get_languages())
        if missing:
            raise RuntimeError(f"Missing OCR languages for {pdf_path.name}: {sorted(missing)}")
    pages = {p.page_number: p.full_text for p in result.page_results}
    if result.failed_pages or not pages or not any(t.strip() for t in pages.values()):
        raise ValueError(f"OCR incomplete for {pdf_path.name}. Check Tesseract and language data.")
    raw = asyncio.run(
        CanonicalFieldExtractor().extract_fields(pages, pdf_path.stem, result.overall_language)
    )
    fields = CanonicalNormalizer().normalize_all(raw)
    return {"fields": {k: v.model_dump(mode="json") for k, v in fields.items()}, "ocr_text": pages}


def matches_evidence(
    expected: dict[str, Any], prediction: dict[str, Any], correct: bool, verbatim: bool
) -> bool | None:
    """Check a labeled positive field against the annotated page and required span."""
    if not expected.get("found") or not expected.get("snippet") or not expected.get("page"):
        return None
    return bool(
        correct
        and verbatim
        and any(
            c.get("page") == expected["page"]
            and verify_citation_in_page(expected["snippet"], c.get("snippet", ""))
            for c in prediction.get("citations", [])
        )
    )


def run_evaluation(
    docs_dir: Path | str = "eval/data/docs",
    labels_dir: Path | str = "eval/data/labels",
    reports_dir: Path | str = "eval/reports",
    run_id: str | None = None,
) -> EvaluationReport:
    """Run full evaluation suite across all labeled documents."""
    docs_path = Path(docs_dir)
    labels_path = Path(labels_dir)
    reports_path = Path(reports_dir)

    if run_id is None:
        run_id = f"run_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S_%f')}"

    run_output_dir = reports_path / run_id
    run_output_dir.mkdir(parents=True, exist_ok=True)

    pdfs = {p.stem: p for p in docs_path.glob("*.pdf")}
    labels = {p.stem: p for p in labels_path.glob("*.json")}
    if not pdfs or pdfs.keys() != labels.keys():
        raise ValueError(
            f"Expected non-empty matching PDF and JSON sets. Unpaired: {sorted(pdfs.keys() ^ labels.keys())}"
        )
    field_results: list[FieldEvalResult] = []
    rule_results: list[RuleEvalResult] = []
    case_predictions_by_pair: dict[str, dict[str, dict[str, Any]]] = {}

    rules_engine = RulesEngine()

    start_time = time.time()

    # Freeze model outputs before opening any reference answers.
    predictions = {doc_id: predict_document(pdfs[doc_id]) for doc_id in sorted(pdfs)}
    for doc_id, pred in predictions.items():
        label = json.loads(labels[doc_id].read_text(encoding="utf-8"))
        if label.get("doc_id") != doc_id or not label.get("fields"):
            raise ValueError(f"Invalid reference for {doc_id}")
        pred_fields = pred["fields"]
        ocr_text = pred["ocr_text"]

        # Track for cross-language consistency
        pair_id = label.get("pair_id")
        lang = label.get("doc_language", "unknown")
        if pair_id:
            if pair_id not in case_predictions_by_pair:
                case_predictions_by_pair[pair_id] = {}
            if lang in case_predictions_by_pair[pair_id]:
                raise ValueError(f"Duplicate language {lang} in pair {pair_id}")
            case_predictions_by_pair[pair_id][lang] = pred_fields

        # Evaluate fields
        for field_name, exp in label.get("fields", {}).items():
            field_pred = pred_fields.get(field_name, {"found": False, "value": None})
            is_match, is_hal, cite_valid = evaluate_field(
                expected=exp,
                predicted=field_pred,
                field_name=field_name,
                ocr_text_by_page=ocr_text,
            )

            field_results.append(
                FieldEvalResult(
                    doc_id=doc_id,
                    field_name=field_name,
                    language=lang,
                    scan_quality=label.get("scan_quality", "digital"),
                    case_type=label.get("case_type", "revenue"),
                    expected_value=exp.get("value"),
                    predicted_value=field_pred.get("value"),
                    expected_found=exp.get("found", False),
                    predicted_found=field_pred.get("found", False),
                    is_match=is_match,
                    is_hallucination=is_hal,
                    citation_valid=cite_valid,
                    evidence_match=matches_evidence(exp, field_pred, is_match, cite_valid),
                    confidence=field_pred.get("confidence", 0.0),
                    needs_review=field_pred.get("needs_review", False),
                )
            )

        # Evaluate draft rules only as a development diagnostic, through the engine.
        rows = rules_engine.evaluate(pred_fields, active_only=False)
        outcomes = {r.rule_id: r.result.value for r in rows}
        for rule_id, exp_result in label.get("rule_expectations", {}).items():
            actual_result = outcomes.get(rule_id, "not_evaluated")
            rule_results.append(
                RuleEvalResult(
                    doc_id=doc_id,
                    rule_id=rule_id,
                    language=lang,
                    expected_result=exp_result,
                    predicted_result=actual_result,
                    is_match=(actual_result == exp_result),
                )
            )

    # Cross-language consistency test on canonical, language-neutral fields
    CANONICAL_CONSISTENCY_FIELDS = {
        "case_number",
        "court_level",
        "case_type",
        "proceeding_type",
        "petitioners",
        "respondents",
        "filing_date",
        "next_hearing_date",
        "current_status",
    }

    cross_lang_results: list[CrossLanguageEvalResult] = []
    for pid, lang_dict in case_predictions_by_pair.items():
        if "hi" in lang_dict and "en" in lang_dict:
            hi_preds = lang_dict["hi"]
            en_preds = lang_dict["en"]

            for k in sorted(CANONICAL_CONSISTENCY_FIELDS):
                hi_val = hi_preds.get(k, {}).get("value")
                en_val = en_preds.get(k, {}).get("value")

                # Co-abstention cannot demonstrate agreement.
                if hi_val is None and en_val is None:
                    continue
                if k in ["petitioners", "respondents"]:
                    # Compare transliterated names
                    consistent = _compare_names_cross_lang(hi_val, en_val)
                elif isinstance(hi_val, dict) and isinstance(en_val, dict):
                    # CanonicalDate / CaseNumber comparisons
                    consistent = _compare_canonical_dicts(hi_val, en_val)
                else:
                    consistent = str(hi_val).strip().lower() == str(en_val).strip().lower()

                cross_lang_results.append(
                    CrossLanguageEvalResult(
                        pair_id=pid,
                        field_name=k,
                        hi_value=hi_val,
                        en_value=en_val,
                        consistent=consistent,
                    )
                )

    total_time = time.time() - start_time

    metadata = {
        "run_id": run_id,
        "timestamp": datetime.now(UTC).isoformat(),
        "total_time_seconds": f"{total_time:.2f}",
        "mode": "local OCR + deterministic extraction + normalization",
        "rules": "development checks (drafts included outside production)",
    }

    report = compute_metrics(field_results, rule_results, cross_lang_results, metadata=metadata)

    # Save report to JSON
    report_dict = {
        "metadata": report.metadata,
        "counts": report.counts,
        "rule_errors": [
            {
                "doc_id": row.doc_id,
                "rule_id": row.rule_id,
                "expected": row.expected_result,
                "actual": row.predicted_result,
            }
            for row in rule_results
            if not row.is_match
        ],
        "field_scores": [
            {
                "doc_id": field.doc_id,
                "field": field.field_name,
                "correct": field.is_match,
                "found": field.predicted_found,
                "expected_present": field.expected_found,
                "verbatim": field.citation_valid if field.predicted_found else None,
                "annotated_evidence": field.evidence_match,
                "needs_review": field.needs_review,
            }
            for field in field_results
        ],
        "status_predictions": {
            name: rec["fields"]["current_status"] for name, rec in predictions.items()
        },
        "summary": {
            "total_docs": report.total_docs,
            "overall_field_accuracy": round(report.overall_field_accuracy, 4),
            "false_present_per_field": round(report.hallucination_rate, 4),
            "verbatim_quote_rate": round(report.citation_accuracy, 4),
            "cross_language_consistency": round(report.cross_language_consistency, 4)
            if cross_lang_results
            else None,
        },
        "by_language": report.by_language,
        "by_scan_quality": report.by_scan_quality,
        "rule_metrics": report.rule_metrics,
        "failures_count": len(report.failures),
        "failures": report.failures,
    }

    with open(run_output_dir / "report.json", "w", encoding="utf-8") as f:
        json.dump(report_dict, f, ensure_ascii=False, indent=2)

    return report


def _compare_names_cross_lang(hi_val: Any, en_val: Any) -> bool:
    if not hi_val or not en_val:
        return False
    if isinstance(hi_val, list) and isinstance(en_val, list):
        if len(hi_val) != len(en_val):
            return False
        hi_keys = {
            item.get("transliteration_key", "") if isinstance(item, dict) else str(item)
            for item in hi_val
        }
        en_keys = {
            item.get("transliteration_key", "") if isinstance(item, dict) else str(item)
            for item in en_val
        }
        return bool(hi_keys) and "" not in hi_keys and hi_keys == en_keys
    return False


def _compare_canonical_dicts(d1: dict[str, Any], d2: dict[str, Any]) -> bool:
    keys = {"iso_date", "precision", "number", "year", "case_type"} & (d1.keys() | d2.keys())
    return bool(keys) and all(k in d1 and k in d2 and d1[k] == d2[k] for k in keys)


def check_ci_gate(report: EvaluationReport) -> bool:
    """Enforce CI gate thresholds per Section 9 of the spec.

    Thresholds:
    - Overall field accuracy >= 0.80
    - False presence per field <= 0.05
    - Verbatim quote rate >= 0.90
    - Cross-language consistency >= 0.95
    - Rule accuracy: all tested rules must pass
    """
    passed = bool(report.total_docs and report.counts.get("paired_fields") and report.rule_metrics)
    if not passed:
        print("Insufficient document, pair or rule coverage")
    print("\n--- CI GATE CHECK ---")

    if report.overall_field_accuracy < 0.80:
        print(f"❌ FAIL: Overall field accuracy {report.overall_field_accuracy:.2%} < 80.00%")
        passed = False
    else:
        print(f"✅ PASS: Overall field accuracy {report.overall_field_accuracy:.2%} >= 80.00%")

    if report.hallucination_rate > 0.05:
        print(f"❌ FAIL: False presence per field {report.hallucination_rate:.2%} > 5.00%")
        passed = False
    else:
        print(f"✅ PASS: False presence per field {report.hallucination_rate:.2%} <= 5.00%")

    if report.citation_accuracy < 0.90:
        print(f"❌ FAIL: Verbatim quote rate {report.citation_accuracy:.2%} < 90.00%")
        passed = False
    else:
        print(f"✅ PASS: Verbatim quote rate {report.citation_accuracy:.2%} >= 90.00%")

    if report.cross_language_consistency < 0.95:
        print(
            f"❌ FAIL: Cross-language consistency {report.cross_language_consistency:.2%} < 95.00%"
        )
        passed = False
    else:
        print(
            f"✅ PASS: Cross-language consistency {report.cross_language_consistency:.2%} >= 95.00%"
        )

    for rid, m in report.rule_metrics.items():
        if m["accuracy"] < 1.0:
            print(f"❌ FAIL: Rule {rid} accuracy {m['accuracy']:.2%} < 100%")
            passed = False
        else:
            print(f"✅ PASS: Rule {rid} accuracy = {m['accuracy']:.2%}")

    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description="Run evaluation harness.")
    parser.add_argument("--docs-dir", default="eval/data/docs")
    parser.add_argument("--labels-dir", default="eval/data/labels")
    parser.add_argument("--reports-dir", default="eval/reports")
    parser.add_argument("--ci-gate", action="store_true", help="Exit with code 1 if CI gate fails")
    args = parser.parse_args()

    report = run_evaluation(args.docs_dir, args.labels_dir, args.reports_dir)

    print("\n================ EVALUATION SUMMARY ================")
    print(f"Total Documents: {report.total_docs}")
    print(f"Overall Field Accuracy: {report.overall_field_accuracy:.2%}")
    print(f"False presence per field:     {report.hallucination_rate:.2%}")
    print(f"Verbatim quote rate:      {report.citation_accuracy:.2%}")
    print(
        "Cross-language consistency:",
        f"{report.cross_language_consistency:.2%}" if report.counts.get("paired_fields") else "N/A",
    )

    print(
        "Correct field with annotated evidence:",
        report.counts["evidence_matched"],
        "/",
        report.counts["evidence_scored"],
    )
    print("Counts:", report.counts)
    print("Report:", Path(args.reports_dir) / report.metadata["run_id"] / "report.json")
    print("\n--- By Language ---")
    for lang, metrics in report.by_language.items():
        print(
            f"  [{lang}]: Accuracy={metrics['accuracy']:.2%}, False presence={metrics['false_present_per_field']:.2%}"
        )

    print("\n--- By Scan Quality ---")
    for q, metrics in report.by_scan_quality.items():
        print(f"  [{q}]: Accuracy={metrics['accuracy']:.2%}")

    if args.ci_gate:
        passed = check_ci_gate(report)
        return 0 if passed else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
