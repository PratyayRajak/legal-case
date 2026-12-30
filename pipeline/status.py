"""Conservative status extraction for Hindi and English court orders."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

MUTATION = re.compile(r"दा[खख़]़?िल[\s\-–—‐]*[खख़]़?ारि[जज़]़?|नामांतरण|नामान्तरण|\bmutation\b", re.I)
# The heading 'दाखिल खारिज' describes a proceeding. Mask it for matching only.
NON_DECISION = re.compile(
    r"\b(?:history|previous(?:ly)?|prior|earlier|lower court|trial court|impugned|precedent|"
    r"prayer|request(?:s|ed)?|sought|seeks?|argu(?:es|ed)|submit(?:s|ted)|prays?|"
    r"(?:is|are|was|were|has|have|had|do|does|did|will|can|could|would|should)not|"
    r"if|may|might|could|should|would|shall|not|never|no|without|interim|objection|"
    r"in part|according to|recalled|witness|testified|said|stated|reported|claimed|permission|leave to|bail|partly|partially|set aside|costs|counsel|time is|cross-examination)\b|n['’]t\b|"
    r"के अनुसार|गवाह|साक्षी|अधिवक्ता|कहा|बताया|पूर्व|अवर न्यायालय|निचली अदालत|प्रार्थना है|अनुरोध|यदि|नहीं|नही|\sन किया|\sन की|"
    r"न जाए|किया जाए|की जाए|किया जाये|की जाये|आपत्ति|अंतरिम|आंशिक|योग्य|निवेदन|स्वीकार करें|खारिज करें",
    re.I,
)
ANCHOR = re.compile(
    r"\b(?:petition|suit|appeal|application|matter|case|order|status|claim)\b|"
    r"आवेदन|याचिका|अपील|पत्रावली|प्रार्थना\s*पत्र|वाद|मुकदमा|आदेश|स्थिति",
    re.I,
)
EXPLICIT = re.compile(
    r"\b(?:final order|current status|present (?:appeal|petition|application))\b|अंतिम आदेश|वर्तमान स्थिति|प्रस्तुत अपील",
    re.I,
)
CUES = {
    "rejected": re.compile(r"\b(?:dismissed|rejected)\b|[खख़]़?ारि[जज़]़?|निरस्त"),
    "allowed": re.compile(r"\b(?:allowed|granted)\b|(?<!अ)स्वीकार|मंजूर"),
    "pending": re.compile(r"\bpending\b|विचाराधीन|लंबित|लम्बित"),
    "disposed": re.compile(r"\bdisposed\b|निस्तारित"),
    "withdrawn": re.compile(r"\bwithdrawn\b|वापस लि[यए]"),
    "stayed": re.compile(r"\bstayed\b|स्थगित"),
}
REASON = re.compile(
    r"(?:क्योंकि|कारण|वादी\s+द्वारा|प्रमाणित\s+प्रति|reason\b|grounds\b|failed\s+to|because\b)", re.I
)


def match_status(sentence: str, *, label: bool = False) -> str | None:
    """Match one unambiguous outcome. Bare labels are for normalization only."""
    text = " ".join(unicodedata.normalize("NFKC", sentence).casefold().split())
    text = MUTATION.sub(" ", text).strip()
    # Remove only a terminal costs adjunct, never a negation of the decision.
    text = re.sub(r"\s+(?:with|without)\s+costs[.!]?$", "", text)
    if NON_DECISION.search(text) or (not label and not ANCHOR.search(text)):
        return None
    if not label and re.search(r"^(?:subject|matter|heading|विषय|प्रकरण)\s*:", text):
        return None
    matches = [value for value, pattern in CUES.items() if pattern.search(text)]
    if len(matches) != 1:
        return None
    # "Pending disposal" alone does not state the status of the current case.
    if matches[0] == "pending" and re.search(
        r"\bpending (?:the |final )?(?:disposal|decision|hearing)\b", text
    ):
        return None
    return matches[0]


# Only join a narrow grammatical boundary on the same page. Slice the
# original text so the citation retains its whitespace and exact wording.
WRAP = re.compile(
    r"(?:\b(?:appeal|application|petition|suit|claim|case) is|(?:आवेदन|याचिका|अपील))"
    r"[ \t]*\r?\n[ \t]*(?:allowed|dismissed|rejected|granted|pending|खारिज|स्वीकार|मंजूर|लंबित)",
    re.I,
)
HISTORY = re.compile(
    r"^(?:(?:case |procedural )?history|background|chronology|घटनाक्रम|इतिहास|पूर्व कार्यवाही)(?:\s*:|$)"
)
ORDER = re.compile(
    r"^(?:(?:final )?order|judgment|decision|current status|आदेश|निर्णय|अंतिम आदेश|वर्तमान स्थिति)"
    r"(?:\s*:|$)"
)


def _passages(text: str) -> list[str]:
    passages: list[str] = []
    start = 0
    joins = {text.index("\n", m.start(), m.end()) for m in WRAP.finditer(text)}
    for boundary in re.finditer(r"(?<=[।.!?])\s+|[\r\n]+", text):
        if boundary.end() - 1 in joins:
            continue
        passages.append(text[start:boundary.start()].strip())
        start = boundary.end()
    passages.append(text[start:].strip())
    return passages


def extract_status(pages: dict[int, str]) -> dict[str, dict[str, Any]]:
    """Prefer explicit final orders and abstain on equally strong conflicting evidence."""
    status: dict[str, Any] = {"found": False, "value": None}
    reason: dict[str, Any] = {"found": False, "value": None}
    result = {"current_status": status, "rejection_reason": reason}
    candidates = []
    # Section membership crosses page breaks. Evidence and reasons cannot.
    historical = False
    attributed = False
    for page, text in sorted(pages.items()):
        previous = ""
        for quote in _passages(text):
            if not quote:
                continue
            reported = attributed
            attributed = bool(re.search(
                r"(?:witness said|counsel stated|गवाह ने कहा|अधिवक्ता ने कहा)\s*:?$", quote, re.I
            ))
            heading = " ".join(quote.casefold().split()).strip(" .-")
            if HISTORY.match(heading):
                historical = True
                previous = ""
                continue
            if ORDER.match(heading):
                historical = False
                previous = ""
            if historical:
                continue
            if reported and not ORDER.match(heading):
                previous = ""
                continue
            value = match_status(quote)
            if value:
                candidates.append((bool(EXPLICIT.search(quote)), value, page, quote, previous))
            previous = quote
    if not candidates:
        return result
    strongest = max(c[0] for c in candidates)
    finalists = [c for c in candidates if c[0] == strongest]
    if len({c[1] for c in finalists}) != 1:
        status["review_reason"] = "Conflicting case outcomes"
        return result
    _, value, page, quote, previous = finalists[-1]
    status.update(found=True, value=value, page=page, snippet=quote)
    if value == "rejected":
        for line in (quote, previous):
            if REASON.search(line) and not re.search(
                r"\b(?:history|earlier|prior)\b|पूर्व", line, re.I
            ):
                reason.update(found=True, value=line, page=page, snippet=line)
                break
    return result
