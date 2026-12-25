"""OCR Degradation Stress Testing Suite.

Evaluates OpenCV preprocessing and text recovery resilience under:
1. Gaussian Blur (simulating unfocused camera captures / lens smudges)
2. Salt & Pepper / Ink Smudge Noise (simulating aged physical paper)
3. Rotation / Angular Skew (-15 deg to +15 deg)
4. Low Contrast & Fading (simulating carbon copy court order sheets)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from pipeline.ocr_engine import preprocess_image_for_ocr


@dataclass
class DegradationLevelResult:
    noise_type: str
    severity: float  # e.g., 0.1 to 0.5
    raw_psnr: float
    preprocessed_psnr: float
    character_error_rate: float
    reference_length: int


def calculate_psnr(original: np.ndarray[Any, Any], degraded: np.ndarray[Any, Any]) -> float:
    """Compute Peak Signal-to-Noise Ratio (PSNR) in decibels."""
    mse = np.mean((original.astype(np.float64) - degraded.astype(np.float64)) ** 2)
    if mse == 0:
        return 100.0
    max_pixel = 255.0
    return float(20 * math.log10(max_pixel / math.sqrt(mse)))


def apply_gaussian_blur(img: np.ndarray[Any, Any], ksize: int) -> np.ndarray[Any, Any]:
    """Simulate camera out-of-focus and lens blur."""
    k = max(3, ksize if ksize % 2 == 1 else ksize + 1)
    return cv2.GaussianBlur(img, (k, k), 0)


def apply_salt_pepper_noise(img: np.ndarray[Any, Any], salt_ratio: float) -> np.ndarray[Any, Any]:
    """Simulate degraded paper, ink specks, and photocopying smudges."""
    noisy = img.copy()
    h, w = noisy.shape[:2]
    num_noise = int(h * w * salt_ratio)
    rng = np.random.default_rng(42)
    ys = rng.integers(0, h, num_noise)
    xs = rng.integers(0, w, num_noise)
    values = rng.choice([0, 255], num_noise)
    noisy[ys, xs] = values[:, None] if noisy.ndim == 3 else values
    return noisy


def apply_skew(img: np.ndarray[Any, Any], angle: float) -> np.ndarray[Any, Any]:
    """Simulate misaligned scanner / slanted camera photograph."""
    h, w = img.shape[:2]
    center = (w // 2, h // 2)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(
        img, matrix, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
    )


def apply_fading(img: np.ndarray[Any, Any], factor: float) -> np.ndarray[Any, Any]:
    """Simulate carbon-copy ink fading and low contrast."""
    # Scale intensities toward white (255)
    faded = cv2.addWeighted(img, factor, np.full_like(img, 255), 1.0 - factor, 0)
    return faded


def character_error_rate(reference: str, observed: str) -> float:
    """Levenshtein distance per reference character, with whitespace normalized."""
    ref, hyp = " ".join(reference.split()), " ".join(observed.split())
    if not ref:
        raise ValueError("An OCR reference must contain text")
    previous = list(range(len(hyp) + 1))
    for i, a in enumerate(ref, start=1):
        row = [i]
        for j, b in enumerate(hyp, start=1):
            row.append(min(previous[j] + 1, row[-1] + 1, previous[j - 1] + int(a != b)))
        previous = row
    return previous[-1] / len(ref)


class OCRDegradationStressTester:
    """Compare Tesseract transcriptions of one synthetic English page to its source."""

    LINES = (
        "IN THE COURT OF SUB-DIVISIONAL OFFICER, LUCKNOW",
        "CASE NO: REV/2023/1042",
        "PETITIONER: RAMESH KUMAR",
        "VERSUS",
        "RESPONDENT: STATE OF U.P. & ANR.",
        "ORDER DATED: 15-03-2023 UNDER SECTION 34",
    )

    def create_synthetic_court_page_image(self) -> np.ndarray[Any, Any]:
        img = np.full((600, 800, 3), 255, dtype=np.uint8)
        for idx, line in enumerate(self.LINES):
            cv2.putText(
                img,
                line,
                (50, 60 + 40 * idx),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7 if idx == 0 else 0.6,
                (0, 0, 0),
                2,
            )
        cv2.rectangle(img, (20, 20), (780, 580), (0, 0, 0), 2)
        return img

    def run_stress_suite(self) -> list[DegradationLevelResult]:
        import pytesseract

        original = self.create_synthetic_court_page_image()
        gray = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY)
        reference = " ".join(self.LINES)
        results = []
        conditions = [
            ("Gaussian Blur", apply_gaussian_blur, [3, 5, 7, 9]),
            ("Salt-Pepper fraction", apply_salt_pepper_noise, [0.05, 0.10, 0.15, 0.20]),
            ("Scanner Skew degrees", apply_skew, [-10, -5, 5, 10]),
            ("Contrast retained", apply_fading, [0.7, 0.5, 0.35]),
        ]
        for name, transform, levels in conditions:
            for severity in levels:
                degraded = transform(original, severity)
                cleaned = preprocess_image_for_ocr(degraded)
                observed = pytesseract.image_to_string(cleaned, lang="eng", config="--psm 6")
                results.append(
                    DegradationLevelResult(
                        noise_type=name,
                        severity=float(severity),
                        raw_psnr=round(
                            calculate_psnr(gray, cv2.cvtColor(degraded, cv2.COLOR_BGR2GRAY)), 2
                        ),
                        preprocessed_psnr=round(calculate_psnr(gray, cleaned), 2),
                        character_error_rate=character_error_rate(reference, observed),
                        reference_length=len(reference),
                    )
                )
        return results
