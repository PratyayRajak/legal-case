"""Paired, synthetic status diagnostics. Run from the project root."""
from __future__ import annotations

import json
from collections.abc import Iterator
from typing import NamedTuple

from pipeline.status import extract_status


class Case(NamedTuple):
    language: str
    family: str
    pages: dict[int, str]
    target: str | None
    evidence: str = ""


def cases() -> Iterator[Case]:
    # Vary one attribute of each of eight source sentences at a time.
    for lang, subjects, verbs, hist, order in [
        ("en", ["appeal", "application"], ["allowed", "dismissed"], "History", "Final order"),
        ("hi", ["अपील", "आवेदन"], ["स्वीकार", "खारिज"], "इतिहास", "अंतिम आदेश"),
    ]:
        for subject in subjects:
            for i, verb in enumerate(verbs):
                target = ["allowed", "rejected"][i]
                en = lang == "en"
                lead = f"The {subject} is" if en else subject
                suffix = "की जाती है।" if subject == "अपील" else "किया जाता है।"
                tail = f"{verb}." if en else f"{verb} {suffix}"
                line = f"{lead} {tail}"
                wrap = f"{lead}\n{tail}"
                other = line.replace(verb, verbs[1 - i])
                neg = f"{lead} not {tail}" if en else line.replace(verb, verb + " नहीं")
                speaker = "The witness said" if en else "गवाह ने कहा"
                yield Case(lang, "plain", {1: line}, target, line)
                yield Case(lang, "wrap", {1: wrap}, target, wrap)
                yield Case(lang, "history", {1: hist + "\n" + line}, None)
                yield Case(lang, "page", {1: hist, 2: line}, None)
                yield Case(lang, "inline", {1: hist + ": " + line, 2: line}, None)
                yield Case(lang, "reset", {1: hist, 2: other, 3: order + "\n" + line}, target, line)
                yield Case(lang, "speaker", {1: f"{speaker} “{line}”"}, None)
                yield Case(lang, "negation", {1: neg}, None)
                yield Case(lang, "conflict", {1: line, 2: other}, None)
                yield Case(lang, "split_page", {1: lead, 2: tail}, None)
                # Challenge the historical section vocabulary.
                yield Case(lang, "chronology", {1: ("Chronology" if en else "घटनाक्रम") + "\n" + line}, None)
                yield Case(lang, "speaker_wrap", {1: speaker + ":\n" + line}, None)
                yield Case(lang, "speaker_page", {1: speaker + ":", 2: line}, None)
                ocr = line.replace(verb, verb[:1] + " " + verb[1:])
                yield Case(lang, "broken_word", {1: ocr}, None)
                if en:
                    for word in ("with", "without"):
                        costs = line[:-1] + " " + word + " costs."
                        yield Case(lang, "costs", {1: costs}, target, costs)


def evaluate(case: Case) -> dict[str, object]:
    result = extract_status(case.pages)["current_status"]
    value, page, quote = result.get("value"), result.get("page"), result.get("snippet")
    if case.target is None:
        passed = not result["found"] and value is None
    else:
        passed = bool(result["found"] and value == case.target and page == max(case.pages)
                      and quote and quote in case.pages[page] and case.evidence in quote)
    return {**case._asdict(), "prediction": value, "page": page, "quote": quote, "passed": passed}


if __name__ == "__main__":
    rows = [evaluate(c) for c in cases()]
    print(json.dumps(rows, ensure_ascii=False, indent=2))
