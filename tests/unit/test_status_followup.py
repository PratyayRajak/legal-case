"""Regression checks for the December report and subsequent page diagnostics."""
import unittest

from pipeline.status import extract_status


class FollowupTests(unittest.TestCase):
    def test_report_sentences(self) -> None:
        rows = [
            ("दाखिल खारिज", None),
            ("दाखिल खारिज\nआवेदन खारिज किया जाता है।", "rejected"),
            ("दाखिल खारिज\nआवेदन स्वीकार किया जाता है।", "allowed"),
            ("आवेदन खारिज नहीं किया जाता है।", None),
            ("The appeal is dismissed.", "rejected"),
            ("The appeal is not dismissed.", None),
            ("The appeal is allowed.", "allowed"),
            ("The appeal is\nallowed.", "allowed"),
            ("The appeal is dismissed. The appeal is allowed.", None),
            ("The appeal is dismissed. Final order: The appeal is allowed.", "allowed"),
            ("History\nThe appeal is dismissed.", None),
            ("Background\nThe appeal is dismissed.\nOrder\nThe appeal is allowed.", "allowed"),
            ("The witness said “the appeal is dismissed”.", None),
            ("The appeal is allowed without costs.", "allowed"),
            ("The appeal is dismissed with costs.", "rejected"),
            ("The appeal is pending.", "pending"),
        ]
        for line, target in rows:
            with self.subTest(line=line):
                field = extract_status({1: line})["current_status"]
                self.assertEqual(field["value"], target)
                self.assertEqual(field["found"], target is not None)
                if target:
                    self.assertIn(field["snippet"], line)
                    self.assertEqual(field["page"], 1)

    def test_history_and_reset(self) -> None:
        for heading, previous, decision in [
            ("History", "The appeal is dismissed.", "Order\nThe appeal is allowed."),
            ("इतिहास", "आवेदन खारिज किया जाता है।", "आदेश\nआवेदन स्वीकार किया जाता है।"),
        ]:
            pages = {1: heading, 2: "", 3: previous}
            self.assertFalse(extract_status(pages)["current_status"]["found"])
            field = extract_status({**pages, 4: decision})["current_status"]
            self.assertEqual((field["value"], field["page"]), ("allowed", 4))
            self.assertIn(field["snippet"], decision)

    def test_fused_negation(self) -> None:
        for text in ("‘The appeal isnot dismissed", "The application wasnot granted.",
                     "The claim cannot be allowed."):
            self.assertFalse(extract_status({1: text})["current_status"]["found"])
        self.assertEqual(extract_status({1: "The appeal is dismissed."})["current_status"]["value"],
                         "rejected")

    def test_scope(self) -> None:
        for line in ["The appeal is not dismissed with costs.", "Costs application is dismissed.",
                     "The witness said:\nThe appeal is allowed.", "The appeal is\n\nallowed."]:
            self.assertFalse(extract_status({1: line})["current_status"]["found"])
        for speaker, words in [("The witness said:", "The appeal is allowed."),
                               ("गवाह ने कहा:", "अपील खारिज की जाती है।")]:
            self.assertFalse(extract_status({1: speaker, 2: words})["current_status"]["found"])
        quote = "The appeal is\r\n  dismissed."
        self.assertEqual(extract_status({1: quote})["current_status"]["snippet"], quote)
        result = extract_status({1: "Because of delay.", 2: "The appeal is dismissed."})
        self.assertFalse(result["rejection_reason"]["found"])
