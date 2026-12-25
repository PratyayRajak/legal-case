"""Extract fields from source pages and flag unsupported or conflicting evidence."""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any

from app.schemas.canonical import (
    Citation,
    ExtractedField,
    Language,
)
from eval.normalize import (
    convert_hindi_digits_to_ascii,
    create_person_name,
    normalize_date,
)
from glossary.loader import GlossaryLoader
from pipeline.interfaces.llm import LLMClient, LLMMessage, StubLLMClient
from pipeline.prompts import EXTRACTION_SYSTEM_PROMPT, EXTRACTION_USER_PROMPT_TEMPLATE
from pipeline.status import MUTATION, extract_status


def _clean_text_for_matching(text: str) -> str:
    """Normalize whitespace and Unicode NFKC for robust substring search."""
    return " ".join(unicodedata.normalize("NFKC", text).split())


def verify_citation_in_page(snippet: str, page_text: str) -> bool:
    """Check if the extracted snippet exists verbatim in the page OCR text."""
    if not snippet or not page_text:
        return False
    norm_snippet = _clean_text_for_matching(snippet)
    norm_page = _clean_text_for_matching(page_text)
    return bool(norm_snippet) and norm_snippet in norm_page


class DeterministicExtractor:
    """Pass 1: Pattern and concept-based extraction for Indian revenue records."""

    def __init__(self, glossary: GlossaryLoader | None = None) -> None:
        self.glossary = glossary or GlossaryLoader()

    def extract(self, pages: dict[int, str], doc_id: str = "doc") -> dict[str, Any]:
        """Extract all fixed canonical fields using deterministic patterns."""
        results: dict[str, Any] = {}

        # 1. Case Number
        case_no_match = None
        for pno, text in pages.items():
            # e.g., वाद संख्या: 104 / 2024 or Case No. 104/2024 or 104 / 2024
            m = re.search(
                r"(?:(?:वाद|अपील)\s*(?:संख्या|सं\.)|मुकदमा\s*नं|Case\s*No\.?)[\s:]*([०-९0-9]+)\s*[\/|\-]\s*([०-९0-9]{4})",
                text,
                re.IGNORECASE,
            )
            if m:
                raw_num = convert_hindi_digits_to_ascii(m.group(1).strip())
                raw_year = int(convert_hindi_digits_to_ascii(m.group(2).strip()))
                snippet = m.group(0)
                case_no_match = {
                    "found": True,
                    "value": {
                        "case_type": "case",
                        "number": raw_num,
                        "year": raw_year,
                        "original_string": f"{raw_num} / {raw_year}",
                    },
                    "page": pno,
                    "snippet": snippet,
                }
                break

        results["case_number"] = case_no_match or {"found": False, "value": None}

        # 2. Court Name & Level
        court_match = None
        for pno, text in pages.items():
            m = re.search(
                r"(?:न्यायालय|(?:In\s*the\s*)?Court\s*of|Before\s+the)\s*([^\n,]+(?:सदर|लखनऊ|Lucknow|District|तहसील)?[^\n]*)",
                text,
                re.IGNORECASE,
            )
            if m:
                snippet = m.group(0).strip()
                val = m.group(1).strip()
                clevel = "district"
                if "high court" in snippet.lower() or "उच्च न्यायालय" in snippet:
                    clevel = "high"
                elif "supreme court" in snippet.lower() or "सर्वोच्च न्यायालय" in snippet:
                    clevel = "supreme"

                court_match = {
                    "court_name": {"found": True, "value": val, "page": pno, "snippet": snippet},
                    "court_level": {
                        "found": True,
                        "value": clevel,
                        "page": pno,
                        "snippet": snippet,
                    },
                }
                break

        if court_match:
            results["court_name"] = court_match["court_name"]
            results["court_level"] = court_match["court_level"]
        else:
            results["court_name"] = {"found": False, "value": None}
            results["court_level"] = {"found": False, "value": None}

        # 3. Case Type & Proceeding Type
        for field in ("case_type", "proceeding_type"):
            results[field] = {"found": False, "value": None}
        proceedings = {
            "mutation": MUTATION,
            "partition": re.compile(r"ब[ंँ]टवारा|विभाजन|\bpartition\b", re.I),
            "boundary_dispute": re.compile(r"सीमांकन|\bboundary dispute\b", re.I),
            "land_acquisition": re.compile(r"भूमि अधिग्रहण|\bland acquisition\b", re.I),
        }
        for pno, text in sorted(pages.items()):
            for kind, pattern in proceedings.items():
                match = pattern.search(text)
                if match:
                    evidence = {"found": True, "page": pno, "snippet": match.group()}
                    results["proceeding_type"] = {**evidence, "value": kind}
                    results["case_type"] = {**evidence, "value": "revenue"}
                    break
            if results["proceeding_type"]["found"]:
                break

        # 4. Petitioners
        pet_match = None
        for pno, text in pages.items():
            m = re.search(
                r"(?:^|\n)[ \t]*(?:वादी|याचिकाकर्ता|अपीलार्थी|Petitioner|Applicant|Appellant)(?:[^\S\n]*:[^\S\n]*|[^\S\n]+)([^\n\r,]+)",
                text,
                re.IGNORECASE,
            )
            if m:
                raw_name = m.group(1).strip()
                snippet = m.group(0).strip()
                # Parse normalized person name
                pname = create_person_name(raw_name)
                pet_match = {
                    "found": True,
                    "value": [
                        {
                            "original": pname.original,
                            "script": pname.script,
                            "transliteration_key": pname.transliteration_key,
                        }
                    ],
                    "page": pno,
                    "snippet": snippet,
                }
                break
        results["petitioners"] = pet_match or {"found": False, "value": None}

        # 5. Respondents
        resp_match = None
        for pno, text in pages.items():
            m = re.search(
                r"(?:^|\n)[ \t]*(?:प्रतिवादी|विपक्षी|प्रत्यर्थी|Respondent|Defendant|Opposite\s+Party)(?:[^\S\n]*:[^\S\n]*|[^\S\n]+)([^\n\r,]+)",
                text,
                re.IGNORECASE,
            )
            if m:
                raw_name = m.group(1).strip()
                snippet = m.group(0).strip()
                pname = create_person_name(raw_name)
                resp_match = {
                    "found": True,
                    "value": [
                        {
                            "original": pname.original,
                            "script": pname.script,
                            "transliteration_key": pname.transliteration_key,
                        }
                    ],
                    "page": pno,
                    "snippet": snippet,
                }
                break
        results["respondents"] = resp_match or {"found": False, "value": None}

        # 6. Filing Date
        filing_match = None
        for pno, text in pages.items():
            m = re.search(
                r"(?:दायर\s*करने\s*की\s*तिथि|संस्थित\s*दिनांक|Filing\s*Date|Date\s*of\s*Filing|दाखिल\s*तिथि)[\s:]*([०-९0-9\/\-\.‐‑]+)",
                text,
                re.IGNORECASE,
            )
            if m:
                raw_date = m.group(1).strip()
                snippet = m.group(0).strip()
                norm_d = normalize_date(raw_date.replace("‐", "-").replace("‑", "-"))
                if norm_d and norm_d.precision.value == "full":
                    filing_match = {
                        "found": True,
                        "value": {
                            "iso_date": norm_d.iso_date,
                            "precision": norm_d.precision.value,
                            "original_string": norm_d.original_string,
                        },
                        "page": pno,
                        "snippet": snippet,
                    }
                    break
        results["filing_date"] = filing_match or {"found": False, "value": None}

        # 7. Next Hearing Date
        next_h_match = None
        for pno, text in pages.items():
            m = re.search(
                r"(?:अगली\s*सुनवाई|आगामी\s*(?:तिथि|सुनवाई)|Next\s*(?:Hearing\s*Date|Date\s*of\s*Hearing)|Adjourned\s*to)[\s:]*([०-९0-9\/\-\.‐‑]+)",
                text,
                re.IGNORECASE,
            )
            if m:
                raw_date = m.group(1).strip()
                snippet = m.group(0).strip()
                norm_d = normalize_date(raw_date.replace("‐", "-").replace("‑", "-"))
                if norm_d and norm_d.precision.value == "full":
                    next_h_match = {
                        "found": True,
                        "value": {
                            "iso_date": norm_d.iso_date,
                            "precision": norm_d.precision.value,
                            "original_string": norm_d.original_string,
                        },
                        "page": pno,
                        "snippet": snippet,
                    }
                    break
        results["next_hearing_date"] = next_h_match or {"found": False, "value": None}

        results.update(extract_status(pages))
        return results


class CanonicalFieldExtractor:
    """Two-pass extraction orchestrator for Indian court files."""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        glossary: GlossaryLoader | None = None,
    ) -> None:
        self.llm_client = llm_client
        self.glossary = glossary or GlossaryLoader()
        self.det_extractor = DeterministicExtractor(self.glossary)

    async def extract_fields(
        self,
        pages_text: dict[int, str],
        doc_id: str,
        overall_lang: str = "hi",
    ) -> dict[str, ExtractedField]:
        """Extract local candidates and compare a second pass if a client is supplied."""
        # Pass 1: Deterministic pattern & glossary extraction
        pass1_dict = self.det_extractor.extract(pages_text, doc_id=doc_id)

        # Pass 2: Semantic LLM extraction (if available and not stub)
        pass2_dict: dict[str, Any] = {}
        attempted_second_pass = False
        if (
            self.llm_client
            and not isinstance(self.llm_client, StubLLMClient)
            and self.llm_client.is_available()
        ):
            attempted_second_pass = True
            combined_doc_text = "\n\n".join(
                f"--- Page {pno} ---\n{text}" for pno, text in sorted(pages_text.items())
            )
            user_prompt = EXTRACTION_USER_PROMPT_TEMPLATE.format(document_text=combined_doc_text)
            try:
                raw_response = await self.llm_client.complete(
                    messages=[
                        LLMMessage(role="system", content=EXTRACTION_SYSTEM_PROMPT),
                        LLMMessage(role="user", content=user_prompt),
                    ]
                )
                response = json.loads(raw_response.content)
                if isinstance(response, dict):
                    pass2_dict = response
            except Exception:
                pass2_dict = {}

        # Reconcile Pass 1 and Pass 2 into ExtractedField models
        extracted: dict[str, ExtractedField] = {}
        target_fields = [
            "case_number",
            "court_name",
            "court_level",
            "case_type",
            "proceeding_type",
            "petitioners",
            "respondents",
            "filing_date",
            "next_hearing_date",
            "current_status",
            "rejection_reason",
        ]

        for fname in target_fields:
            p1 = pass1_dict.get(fname, {"found": False, "value": None})
            p2 = pass2_dict.get(fname)

            reasons: list[str] = []
            chosen = p1
            if attempted_second_pass and (
                not isinstance(p2, dict) or type(p2.get("found")) is not bool
            ):
                reasons.append("Second pass returned no usable field")
            if isinstance(p2, dict) and p2.get("found") is False and p1.get("found"):
                reasons.append("Second pass did not find this field")
                if fname == "current_status":
                    chosen = {}
            if isinstance(p2, dict) and p2.get("found") is True:
                page, snippet = p2.get("page"), p2.get("snippet")
                valid = (
                    type(page) is int
                    and isinstance(snippet, str)
                    and verify_citation_in_page(snippet, pages_text.get(page, ""))
                    and p2.get("value") is not None
                )
                if not valid:
                    reasons.append("Unverified second-pass citation")
                    if (
                        fname == "current_status"
                        and p1.get("found")
                        and p2.get("value") != p1.get("value")
                    ):
                        chosen = {}
                elif p1.get("found") and p1["value"] != p2["value"]:
                    reasons.append("Extraction passes disagree")
                    if fname == "current_status":
                        chosen = {}
                elif not p1.get("found"):
                    if fname in {"current_status", "rejection_reason"}:
                        reasons.append("No corroborating decision evidence")
                    else:
                        chosen = p2
                        reasons.append("Second pass only")
            if fname == "rejection_reason" and extracted["current_status"].value != "rejected":
                chosen = {}
            if not chosen.get("found") or chosen.get("value") is None:
                if fname == "current_status":
                    reasons.append(p1.get("review_reason", "No unambiguous current decision"))
                extracted[fname] = ExtractedField(
                    field=fname,
                    found=False,
                    confidence=0.0,
                    needs_review=bool(reasons),
                    review_reasons=reasons,
                )
                continue

            pno = chosen["page"]
            snippet = chosen["snippet"]
            verified = verify_citation_in_page(snippet, pages_text.get(pno, ""))
            if not verified:
                reasons.append("Citation could not be located on its page")
            lang = (
                Language(overall_lang)
                if overall_lang in Language._value2member_map_
                else Language.unknown
            )
            # Backwards-compatible binary evidence indicator, not a probability.
            extracted[fname] = ExtractedField(
                field=fname,
                value=chosen["value"],
                found=True,
                confidence=float(verified and not reasons),
                citations=[Citation(doc_id=doc_id, page=pno, snippet=snippet, lang=lang)]
                if verified
                else [],
                needs_review=bool(reasons),
                review_reasons=reasons,
            )
        return extracted
