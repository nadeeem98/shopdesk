"""Local failure test: a good model must pass the gate and a bad one must be blocked."""
import json
import sys
import tempfile
from pathlib import Path

import joblib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import evaluate  # noqa: E402
from train import train  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def run(corrupt_labels):
    with tempfile.TemporaryDirectory() as folder:
        train(ROOT / "data/train.csv", folder, corrupt_labels)
        return evaluate(joblib.load(Path(folder) / "model.joblib"), ROOT / "data/test.csv", ROOT / "ml/gate.json")


if __name__ == "__main__":
    print("Release gate:", json.loads((ROOT / "ml/gate.json").read_text()))
    ok = True
    for title, corrupt, expected in (("Normal model", False, 1), ("Model trained on corrupted labels", True, 0)):
        report = run(corrupt)
        passed = report["gate"]["passed"]
        ok = ok and passed == expected
        print(f"\n{title}\n  macro F1: {report['metrics']['macro_f1']}\n  recall:   {report['metrics']['recall']}")
        print("  decision:", "PASS - would be registered" if passed else "BLOCKED - not registered")
        for reason in report["gate"]["reasons"]:
            print("   -", reason)
    print("\nGate test", "succeeded" if ok else "FAILED")
    sys.exit(0 if ok else 1)
