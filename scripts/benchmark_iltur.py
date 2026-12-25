"""Score extracted party names against L-NER annotations or explicit synthetic fixtures."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from eval.iltur_adapter import ILTURBenchmarkAdapter, evaluate_parties, offline_records
from pipeline.extractor import DeterministicExtractor


def run_benchmark(
    num_samples: int = 20,
    output_path: str = "eval/reports/party_scores.json",
    *,
    offline: bool = False,
) -> dict[str, Any]:
    if num_samples < 1:
        raise ValueError("Provide at least one sample")
    adapter = ILTURBenchmarkAdapter()
    if offline:
        records = offline_records(adapter.load_samples())[:num_samples]
        source = "synthetic"
    else:
        records = adapter.load_live_lner_samples(max_samples=num_samples)
        if not records:
            raise RuntimeError(
                "No live IL-TUR data. Check dataset access and HF_TOKEN. No scores produced."
            )
        source = "Exploration-Lab/IL-TUR lner fold_1 (first records)"
    result = evaluate_parties(records, DeterministicExtractor(), source)
    result["metric"] = "micro exact match of distinct (party role, normalized name) per document"
    result["requested"] = num_samples
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--out", default="eval/reports/party_scores.json")
    parser.add_argument("--offline", action="store_true", help="Use two synthetic fixtures only")
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.samples, args.out, offline=args.offline), indent=2))
