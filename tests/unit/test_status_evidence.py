"""Diagnostic tests for status extraction in PratyayRajak/legal-case.

These synthetic cases exercise DeterministicExtractor directly, before OCR,
masking, optional LLM calls, normalization and rule checks. Several should fail
on revision 4e1d604. Use them for development, never as held-out evidence.

The annotation convention here is the latest explicit status of the main
application. Where the text states no such status, use found=False and
value=None. For positive cases, the cited passage must come from the
annotated page and include the words that express the status. This check
is specific to the examples. General evaluation needs human evidence labels.
"""

from __future__ import annotations

import unicodedata
import unittest

from pipeline.extractor import DeterministicExtractor


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


class StatusEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.extractor = DeterministicExtractor()

    def check_status(
        self,
        pages: dict[int, str],
        expected: str | None,
        evidence: str = "",
        page: int = 1,
    ) -> None:
        output = self.extractor.extract(pages, doc_id=self._testMethodName)
        field = output["current_status"]
        detail = f"Expected {expected!r}. Extractor returned {field!r}"
        self.assertEqual(field.get("found"), expected is not None, detail)
        self.assertEqual(field.get("value"), expected, detail)
        if expected is None:
            return
        self.assertEqual(field.get("page"), page, detail)
        quote = normalize(field.get("snippet") or "")
        self.assertTrue(quote, "Missing evidence. " + detail)
        self.assertIn(quote, normalize(pages[page]), "Quote absent from page. " + detail)
        self.assertIn(normalize(evidence), quote, "Quote misses the decision. " + detail)

    def test_hindi_rejected_control(self) -> None:
        self.check_status(
            {1: "प्रकरण: नामांतरण\nआदेश: आवेदन खारिज किया जाता है।"},
            "rejected",
            "खारिज किया जाता है",
        )

    def test_hindi_heading_is_not_rejection_evidence(self) -> None:
        self.check_status(
            {1: "प्रकरण: नामांतरण (दाखिल खारिज)\nआदेश: आवेदन खारिज किया जाता है।"},
            "rejected",
            "खारिज किया जाता है",
        )

    def test_hindi_changed_decision_same_heading(self) -> None:
        self.check_status(
            {1: "प्रकरण: नामांतरण (दाखिल खारिज)\nआदेश: आवेदन स्वीकार किया गया।"},
            "allowed",
            "स्वीकार किया गया",
        )

    def test_hindi_no_decision_same_heading(self) -> None:
        self.check_status({1: "प्रकरण: नामांतरण (दाखिल खारिज)"}, None)

    def test_english_rejected_control(self) -> None:
        self.check_status(
            {1: "Matter: Mutation\nOrder: The application is dismissed."},
            "rejected",
            "application is dismissed",
        )

    def test_english_allowed_requires_source_language_quote(self) -> None:
        self.check_status(
            {1: "Matter: Mutation\nOrder: The application is allowed."},
            "allowed",
            "application is allowed",
        )

    def test_previous_dismissal_is_not_current_order(self) -> None:
        self.check_status(
            {
                1: "History: An earlier petition was dismissed.",
                2: "Final order: The present application is allowed.",
            },
            "allowed",
            "present application is allowed",
            page=2,
        )

    def test_mixed_language_explicit_pending(self) -> None:
        self.check_status(
            {1: "विषय: दाखिल खारिज\nCurrent status: Application pending."},
            "pending",
            "application pending",
        )


if __name__ == "__main__":
    unittest.main()
