"""
CLI for the PartitionSHAP Fidelity Tests on test.csv (CD-2 Table 3) (<= 256 LOC).
Draws a random test sample with a fixed seed and stores the result per model in the metrics file.

  python scripts/evaluate_explanations.py --target trust --samples 400
"""

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import SPLITS_DIR  # noqa: E402
from backend.services.indobert_evaluation import update_metrics_file  # noqa: E402
from backend.services.model_targets import TARGETS  # noqa: E402
from backend.services.xai_fidelity import evaluate_xai_fidelity  # noqa: E402

SEED = 42


def sample_test_reviews(samples: int, data_dir: str = SPLITS_DIR) -> List[str]:
    """Draws a simple random sample, so coverage represents the real mix of test reviews."""
    test = pd.read_csv(os.path.join(data_dir, "test.csv"))
    return test.sample(min(samples, len(test)), random_state=SEED)["teks_ulasan_mentah"].astype(str).tolist()


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    """Runs the fidelity tests of one model and stores the result under its target."""
    parser = argparse.ArgumentParser(description="Uji fidelitas PartitionSHAP pada sampel data uji.")
    parser.add_argument("--target", choices=tuple(TARGETS), required=True)
    parser.add_argument("--samples", type=int, default=400)
    args = parser.parse_args(argv)
    result = evaluate_xai_fidelity(sample_test_reviews(args.samples), target=args.target)
    update_metrics_file(args.target, {"xai_fidelity": result})
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
    return result


if __name__ == "__main__":
    main()
