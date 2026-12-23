"""
CLI to Train and Evaluate One Single-Task Model at a Time (CD-3 §1.3.3) (<= 256 LOC).
Training resumes from its last finished epoch when the same command is run again. A score below 85% is
reported, never hidden: test.csv is for the final evaluation and must not be used to tune a model.

  python scripts/train_and_evaluate.py train --target trust
  python scripts/train_and_evaluate.py evaluate --target trust
"""

import argparse
import json
import os
import sys
from typing import List, Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.services.indobert_evaluation import evaluate_target_model  # noqa: E402
from backend.services.indobert_training import train_target_model  # noqa: E402
from backend.services.model_targets import TARGETS  # noqa: E402


def main(argv: Optional[List[str]] = None) -> None:
    """Runs the requested stage for one target and prints its JSON result."""
    parser = argparse.ArgumentParser(description="Latih atau evaluasi satu model IndoBERT single-task.")
    parser.add_argument("stage", choices=("train", "evaluate"))
    parser.add_argument("--target", choices=tuple(TARGETS), required=True)
    parser.add_argument("--model-dir", default=None, help="Folder model (default: folder resmi target).")
    args = parser.parse_args(argv)
    model_dir = args.model_dir or TARGETS[args.target].model_dir
    if args.stage == "train":
        result = train_target_model(args.target, output_dir=model_dir)
    else:
        result = evaluate_target_model(args.target, model_dir=model_dir)
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
