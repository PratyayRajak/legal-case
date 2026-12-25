"""IL-TUR (Indian Legal Text Understanding & Reasoning) Adapter.

Academic Citation:
Joshi et al., 'IL-TUR: Benchmark for Indian Legal Text Understanding and Reasoning',
ACL 2024 (IIT Kanpur & IIT Kharagpur).

Downloads selected Parquet splits. The two offline fixtures are synthetic.
"""

from __future__ import annotations

import io
import os
import unicodedata
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class ILTURSample:
    id: str
    tokens: list[str]
    ner_tags: list[str]
    statutes: list[str]
    court: str
    language: str


# Reference offline samples for deterministic local testing
OFFLINE_IL_TUR_SAMPLES: list[ILTURSample] = [
    ILTURSample(
        id="IL_TUR_NER_001",
        tokens=[
            "In",
            "the",
            "Court",
            "of",
            "Sub-Divisional",
            "Officer",
            ",",
            "Sadar",
            ",",
            "Lucknow",
            ".",
            "Ramesh",
            "Kumar",
            "versus",
            "Suresh",
            "Singh",
            ".",
            "Application",
            "under",
            "Section",
            "34",
            "of",
            "UP",
            "Revenue",
            "Code",
            "2006",
            ".",
        ],
        ner_tags=[
            "O",
            "O",
            "B-COURT",
            "I-COURT",
            "I-COURT",
            "I-COURT",
            "O",
            "B-COURT",
            "O",
            "B-COURT",
            "O",
            "B-PETITIONER",
            "I-PETITIONER",
            "O",
            "B-RESPONDENT",
            "I-RESPONDENT",
            "O",
            "O",
            "O",
            "B-STATUTE",
            "I-STATUTE",
            "O",
            "B-STATUTE",
            "I-STATUTE",
            "I-STATUTE",
            "I-STATUTE",
            "O",
        ],
        statutes=["UP Revenue Code 2006, Section 34"],
        court="district",
        language="en",
    ),
    ILTURSample(
        id="IL_TUR_NER_002",
        tokens=[
            "न्यायालय",
            "उप-जिलाधिकारी",
            "सदर",
            "वाराणसी",
            "।",
            "रामलाल",
            "पुत्र",
            "हरिकिशन",
            "बनाम",
            "श्यामलाल",
            "।",
            "दाखिल",
            "खारिज",
            "प्रार्थना",
            "पत्र",
            "धारा",
            "35",
            "।",
            "आदेश",
            "दिनांक",
            "12-05-2023",
            "को",
            "पारित",
            "किया",
            "गया",
            "।",
        ],
        ner_tags=[
            "B-COURT",
            "I-COURT",
            "I-COURT",
            "I-COURT",
            "O",
            "B-PETITIONER",
            "O",
            "O",
            "O",
            "B-RESPONDENT",
            "O",
            "B-PROCEEDING",
            "I-PROCEEDING",
            "O",
            "O",
            "B-STATUTE",
            "I-STATUTE",
            "O",
            "O",
            "O",
            "B-DATE",
            "O",
            "O",
            "O",
            "O",
            "O",
        ],
        statutes=["UP Revenue Code 2006, Section 35"],
        court="district",
        language="hi",
    ),
]


class ILTURBenchmarkAdapter:
    """Adapter for testing our Court Brief Engine against the official IL-TUR benchmark."""

    BASE_URL = "https://huggingface.co/datasets/Exploration-Lab/IL-TUR/resolve/main"

    def __init__(self, hf_token: str | None = None) -> None:
        self.hf_token = hf_token or self._get_token_from_env()

    def _get_token_from_env(self) -> str | None:
        token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
        if not token:
            try:
                with open(".env", encoding="utf-8") as f:
                    for line in f:
                        if line.strip().startswith("HF_TOKEN="):
                            token = line.strip().split("=", 1)[1]
                            break
            except Exception:
                pass
        return token

    def is_authenticated(self) -> bool:
        """Check for a configured token. Only a live request can establish access."""
        return bool(self.hf_token and len(self.hf_token) > 10)

    def load_live_lner_samples(self, max_samples: int = 10) -> list[dict[str, Any]]:
        """Stream real Legal NER samples from IL-TUR."""
        if not self.is_authenticated():
            return []

        url = f"{self.BASE_URL}/lner/fold_1-00000-of-00001.parquet"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.hf_token}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                import pandas as pd

                df = pd.read_parquet(io.BytesIO(resp.read()))
                records: list[dict[str, Any]] = df.head(max_samples).to_dict(orient="records")
                return records
        except Exception as exc:
            raise RuntimeError("Unable to read the requested IL-TUR split") from exc

    def load_live_summarization_samples(self, max_samples: int = 5) -> list[dict[str, Any]]:
        """Stream real legal document + summary pairs from IL-TUR."""
        if not self.is_authenticated():
            return []

        url = f"{self.BASE_URL}/summ/test-00000-of-00001.parquet"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.hf_token}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                import pandas as pd

                df = pd.read_parquet(io.BytesIO(resp.read()))
                records: list[dict[str, Any]] = df.head(max_samples).to_dict(orient="records")
                return records
        except Exception as exc:
            raise RuntimeError("Unable to read the requested IL-TUR split") from exc

    def load_samples(self) -> list[ILTURSample]:
        """Synthetic unit-test fixtures. Never substitute for a live benchmark."""
        return OFFLINE_IL_TUR_SAMPLES

    def evaluate_extractor_on_iltur(self, extractor: Any) -> dict[str, Any]:
        """Offline diagnostic, explicitly labeled as synthetic."""
        return evaluate_parties(offline_records(self.load_samples()), extractor, "synthetic")


def offline_records(samples: list[ILTURSample]) -> list[dict[str, Any]]:
    """Convert token BIO fixtures to the character offsets used by L-NER."""
    rows = []
    for sample in samples:
        spans: list[dict[str, Any]] = []
        offset = 0
        for token, tag in zip(sample.tokens, sample.ner_tags, strict=True):
            prefix, _, role = tag.partition("-")
            if role in {"PETITIONER", "RESPONDENT"}:
                if prefix == "B":
                    spans.append({"label": role, "start": offset, "end": offset + len(token)})
                elif prefix == "I":
                    spans[-1]["end"] = offset + len(token)
            offset += len(token) + 1
        rows.append({"text": " ".join(sample.tokens), "id": sample.id, "spans": spans})
    return rows


def _name(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def score_counts(tp: int, fp: int, fn: int) -> dict[str, Any]:
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
    }


def evaluate_parties(records: list[dict[str, Any]], extractor: Any, source: str) -> dict[str, Any]:
    """Exact unique (role, name) sets within each case, not an official span score."""
    role_map = {
        "0": "petitioners",
        "APP": "petitioners",
        "PETITIONER": "petitioners",
        "1": "respondents",
        "RESP": "respondents",
        "RESPONDENT": "respondents",
    }
    if not records:
        raise ValueError("No records supplied")
    tp = fp = fn = 0
    for row in records:
        text = row["text"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Missing L-NER text")
        case_id = str(row["id"])
        if hasattr(extractor, "extract"):
            fields = extractor.extract({1: text}, doc_id=case_id)
        else:
            fields = extractor.extract_from_text(text, doc_id=case_id, page=1)["fields"]
        observed = set()
        for role in ("petitioners", "respondents"):
            field = fields.get(role, {})
            if not field.get("found"):
                continue
            values = field["value"] if isinstance(field["value"], list) else [field["value"]]
            for value in values:
                name = value.get("original") if isinstance(value, dict) else value
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("Found party has no name")
                observed.add((role, _name(name)))
        expected = set()
        for span in row["spans"]:
            role = role_map.get(str(span["label"]).upper())
            if role:
                start, end = int(span["start"]), int(span["end"])
                if not 0 <= start < end <= len(text):
                    raise ValueError(f"Invalid entity span in {case_id}")
                expected.add((role, _name(text[start:end])))
        tp += len(expected & observed)
        fp += len(observed - expected)
        fn += len(expected - observed)
    if not tp + fn:
        raise ValueError("No supported party annotations in this sample")
    return {"source": source, "total_benchmark_samples": len(records), **score_counts(tp, fp, fn)}
