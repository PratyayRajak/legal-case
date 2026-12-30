"""Measure the same short examples as source text and at three font sizes."""
from __future__ import annotations

import json
import os
import subprocess
from collections import Counter
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from pipeline.status import CUES, extract_status
from scripts.status_study import cases


@lru_cache(maxsize=None)
def recognize(text: str, language: str, pixels: int) -> str:
    if not pixels:
        return text
    if not features.check("raqm"):
        raise RuntimeError("A Pillow build with libraqm is required for Hindi shaping")
    root = Path(os.getenv("NOTO_DIR", "/usr/share/fonts/truetype/noto"))
    filename = "NotoSansDevanagari-Regular.ttf" if language == "hi" else "NotoSans-Regular.ttf"
    font = ImageFont.truetype(str(root / filename), pixels, layout_engine=ImageFont.Layout.RAQM)
    spacing = max(2, pixels // 4)
    box = ImageDraw.Draw(Image.new("L", (1, 1))).multiline_textbbox(
        (0, 0), text, font=font, spacing=spacing
    )
    left, top, right, bottom = box
    page = Image.new("L", (right - left + 40, bottom - top + 40), 255)
    ImageDraw.Draw(page).multiline_text((20 - left, 20 - top), text, font=font, fill=0, spacing=spacing)
    buf = BytesIO()
    page.save(buf, format="PNG")
    output = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "hin" if language == "hi" else "eng", "--psm", "6"],
        input=buf.getvalue(), capture_output=True, check=True, timeout=20,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    return output.stdout.decode("utf8").strip()


def first_keyword(pages: dict[int, str]) -> str | None:
    for text in pages.values():
        hits = [(m.start(), key) for key, regex in CUES.items() if (m := regex.search(text.casefold()))]
        if hits:
            return min(hits)[1]
    return None


def study() -> list[dict]:
    rows = []
    for case in cases():
        if case.family not in {"plain", "wrap", "page", "reset", "speaker", "negation"}:
            continue
        for size in (0, 32, 16, 10):
            pages = {n: recognize(t, case.language, size) for n, t in case.pages.items()}
            result = extract_status(pages)["current_status"]
            rows.append({
                "language": case.language, "family": case.family, "pixels": size,
                "source": case.pages, "readout": pages, "target": case.target,
                "keyword": first_keyword(pages), "context": result.get("value"),
                "page": result.get("page"), "quote": result.get("snippet"),
            })
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    summary = []
    for size in (0, 32, 16, 10):
        for language in ("en", "hi"):
            group = [r for r in rows if r["language"] == language and r["pixels"] == size]
            for method in ("keyword", "context"):
                counts: Counter[str] = Counter()
                for row in group:
                    if row[method] == row["target"]:
                        counts["withheld" if row["target"] is None else "correct"] += 1
                    elif row[method] is None:
                        counts["miss"] += 1
                    else:
                        counts["wrong"] += 1
                summary.append({"pixels": size, "language": language, "method": method,
                                **{key: counts[key] for key in ("correct", "withheld", "miss", "wrong")}})
    return summary


if __name__ == "__main__":
    rows = study()
    print(json.dumps({"summary": summarize(rows), "rows": rows}, ensure_ascii=False, indent=2))
