"""Score a model on the test set and decide whether it passes the release gate.

The cloud pipeline and the local failure test both use this file, so they apply
the same rule.
"""
import argparse
import csv
import json
import tarfile
from pathlib import Path

import joblib
from sklearn.metrics import confusion_matrix, f1_score, recall_score


def evaluate(model, test_csv, gate_json):
    with open(test_csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    gate = json.loads(Path(gate_json).read_text())
    truth = [r["label"] for r in rows]
    predicted = model.predict([r["text"] for r in rows])
    names = sorted(set(truth))
    macro_f1 = f1_score(truth, predicted, average="macro")
    recalls = recall_score(truth, predicted, labels=names, average=None, zero_division=0)

    reasons = []
    if macro_f1 < gate["min_macro_f1"]:
        reasons.append(f"macro F1 {macro_f1:.3f} is below {gate['min_macro_f1']}")
    for name, recall in zip(names, recalls):
        if recall < gate["min_class_recall"]:
            reasons.append(f"recall for '{name}' {recall:.3f} is below {gate['min_class_recall']}")

    return {
        "metrics": {
            "macro_f1": round(float(macro_f1), 4),
            "recall": {n: round(float(r), 4) for n, r in zip(names, recalls)},
            "labels": names,
            "confusion_matrix": confusion_matrix(truth, predicted, labels=names).tolist(),
            "test_rows": len(rows),
        },
        "gate": {"passed": 0 if reasons else 1, "thresholds": gate, "reasons": reasons},
    }


if __name__ == "__main__":
    base = "/opt/ml/processing"
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", default=f"{base}/model")
    parser.add_argument("--test-csv", default=f"{base}/test/test.csv")
    parser.add_argument("--gate", default=str(Path(__file__).resolve().parent / "gate.json"))
    parser.add_argument("--out", default=f"{base}/evaluation")
    args = parser.parse_args()

    model_dir = Path(args.model_dir)
    archive = model_dir / "model.tar.gz"
    if archive.exists():
        with tarfile.open(archive) as tar:
            tar.extract("model.joblib", model_dir)
    report = evaluate(joblib.load(model_dir / "model.joblib"), args.test_csv, args.gate)
    Path(args.out).mkdir(parents=True, exist_ok=True)
    (Path(args.out) / "evaluation.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
