"""Checks for evidence scope, missing references and accidental label leakage."""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path

import pytest

from eval.iltur_adapter import ILTURBenchmarkAdapter, evaluate_parties
from eval.metrics import compute_metrics, evaluate_field
from eval.run_eval import check_ci_gate, matches_evidence, run_evaluation
from pipeline.extractor import (
    CanonicalFieldExtractor,
    DeterministicExtractor,
    verify_citation_in_page,
)
from pipeline.interfaces.llm import LLMResponse
from pipeline.normalizer import CanonicalNormalizer
from pipeline.retriever import HybridRetriever
from scripts.benchmark_iltur import run_benchmark


@pytest.mark.parametrize(
    "text",
    [
        "The application is not dismissed.",
        "The advocate requested that the petition be dismissed.",
        "The earlier petition was dismissed.",
        "आवेदन खारिज नहीं किया गया।",
        "दाखिल-खारिज",
        "प्रार्थना पत्र दाख़िल ख़ारिज",
        "याचिका खारिज योग्य है।",
        "Case history:\nThe petition was dismissed.",
        "Order: The application is dismissed.\nOrder: The application is allowed.",
        "The application is pending disposal of the appeal.",
    ],
)
def test_unresolved_cases_abstain(text):
    fields = asyncio.run(CanonicalFieldExtractor().extract_fields({1: text}, "example"))
    status = fields["current_status"]
    assert not status.found and status.value is None and status.needs_review
    assert not status.citations and status.confidence == 0
    assert not fields["rejection_reason"].found


def test_mutation_is_a_proceeding_not_a_status():
    normalizer = CanonicalNormalizer()
    assert normalizer.normalize_status("दाखिल खारिज")[1] is True
    assert normalizer.normalize_proceeding_type("दाखिल खारिज")[0].value == "mutation"
    fields = DeterministicExtractor().extract(
        {1: "प्रकरण: दाखिल खारिज\nआदेश: अपील स्वीकार की जाती है। अवर न्यायालय का आदेश निरस्त किया जाता है।"}
    )
    assert fields["current_status"]["value"] == "allowed"
    assert "निरस्त" not in fields["current_status"]["snippet"]


def test_llm_disagreement_cannot_override_order():
    class ConflictingClient:
        def is_available(self):
            return True

        async def complete(self, messages):
            status = dict(found=True, value="rejected", page=1, snippet="दाखिल खारिज")
            return LLMResponse(json.dumps({"current_status": status}), "test", 1, 1)

    fields = asyncio.run(
        CanonicalFieldExtractor(ConflictingClient()).extract_fields(
            {1: "दाखिल खारिज\nआदेश: आवेदन स्वीकार किया गया।"}, "test"
        )
    )
    assert fields["current_status"].needs_review
    assert not fields["current_status"].found


def test_real_quote_is_insufficient():
    expected = dict(found=True, value="rejected", page=1, snippet="आवेदन खारिज किया जाता है।")
    predicted = dict(found=True, value="rejected", citations=[dict(page=1, snippet="दाखिल खारिज")])
    correct, _, verbatim = evaluate_field(
        expected, predicted, "current_status", {1: "दाखिल खारिज\nआवेदन खारिज किया जाता है।"}
    )
    assert correct and verbatim
    assert matches_evidence(expected, predicted, correct, verbatim) is False
    assert not verify_citation_in_page("    ", "any text")


def test_reference_changes_only_affect_scoring(tmp_path: Path):
    docs, labels = tmp_path / "docs", tmp_path / "labels"
    docs.mkdir()
    labels.mkdir()
    name = "REV_001_HI"
    src = Path("eval/data")
    shutil.copy(src / "docs" / f"{name}.pdf", docs)
    label = json.loads((src / "labels" / f"{name}.json").read_text(encoding="utf-8"))
    reference = labels / f"{name}.json"
    reference.write_text(json.dumps(label), encoding="utf-8")
    a = run_evaluation(docs, labels, tmp_path, "a")
    label["fields"]["current_status"].update(value="allowed", snippet="invented text")
    reference.write_text(json.dumps(label), encoding="utf-8")
    b = run_evaluation(docs, labels, tmp_path, "b")
    predictions = [
        json.loads((tmp_path / k / "report.json").read_text(encoding="utf-8"))[
            "status_predictions"
        ][name]
        for k in ("a", "b")
    ]
    assert predictions[0] == predictions[1]
    assert predictions[0]["value"] == "rejected"
    assert "दाखिल" not in predictions[0]["citations"][0]["snippet"]
    assert a.counts["correct"] == b.counts["correct"] + 1
    assert not check_ci_gate(a)  # no language pair
    reference.unlink()
    with pytest.raises(ValueError, match="Unpaired"):
        run_evaluation(docs, labels, tmp_path, "missing")


def test_fail_closed_and_no_fake_coverage(monkeypatch, tmp_path):
    assert not check_ci_gate(compute_metrics([], [], []))
    monkeypatch.setattr(ILTURBenchmarkAdapter, "load_live_lner_samples", lambda *args, **kwargs: [])
    out = tmp_path / "scores.json"
    with pytest.raises(RuntimeError, match="No live"):
        run_benchmark(output_path=str(out))
    assert not out.exists()
    assert run_benchmark(output_path=str(out), offline=True)["source"] == "synthetic"
    assert HybridRetriever().embedder is None


def test_party_span_score_uses_names_and_roles():
    rows = [
        {
            "id": "example",
            "text": "Applicant: Alex\nRespondent: Blake",
            "spans": [{"label": 0, "start": 11, "end": 15}, {"label": 1, "start": 28, "end": 33}],
        }
    ]
    assert evaluate_parties(rows, DeterministicExtractor(), "test")["tp"] == 2
    rows[0]["spans"][0]["label"] = 1
    assert evaluate_parties(rows, DeterministicExtractor(), "test")["tp"] == 1


def test_missing_dict_keys_cannot_match():
    expected = {"found": True, "value": {"year": 2024, "number": "01"}}
    predicted = {"found": True, "value": {}}
    assert not evaluate_field(expected, predicted, "case_number")[0]


def test_reference_metric_ignores_pdf_whitespace_only():
    ref = {"found": True, "value": "आवेदन खारिज"}
    assert evaluate_field(ref, {"found": True, "value": "आवेदन\u00a0खारिज"}, "reason")[0]
    assert not evaluate_field(ref, {"found": True, "value": "आवेदन खारिज नहीं"}, "reason")[0]


def test_truncated_model_reply_is_visible_for_review():
    class TruncatedClient:
        def is_available(self):
            return True

        async def complete(self, messages):
            return LLMResponse('{"current_status":', "test", 1, 1)

    fields = asyncio.run(
        CanonicalFieldExtractor(TruncatedClient()).extract_fields(
            {1: "Final order: The petition is dismissed."}, "test"
        )
    )
    assert fields["current_status"].needs_review
    assert fields["current_status"].confidence == 0.0
