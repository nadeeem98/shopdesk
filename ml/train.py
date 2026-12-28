"""Train the message classifier. Runs on a laptop and inside SageMaker."""
import argparse
import csv
import random
import shutil
import tarfile
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r["text"] for r in rows], [r["label"] for r in rows]


def train(train_csv, model_dir, corrupt_labels=False):
    texts, labels = read_csv(train_csv)
    if corrupt_labels:
        # Used only to prove that the gate rejects a bad model.
        random.Random(0).shuffle(labels)
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
        LogisticRegression(C=10, max_iter=1000),
    )
    model.fit(texts, labels)

    model_dir = Path(model_dir)
    (model_dir / "code").mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_dir / "model.joblib")
    # Ship the serving code with the model, so an old version can be redeployed as it was.
    shutil.copy(Path(__file__).resolve().parent / "inference.py", model_dir / "code" / "inference.py")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--corrupt-labels", default="no", choices=["yes", "no"])
    parser.add_argument("--train-dir", default="data")
    parser.add_argument("--model-dir", default="build/model")
    parser.add_argument("--archive", help="also pack the model as a model.tar.gz for SageMaker")
    args = parser.parse_args()
    train(Path(args.train_dir) / "train.csv", args.model_dir, args.corrupt_labels == "yes")
    if args.archive:
        Path(args.archive).parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(args.archive, "w:gz") as tar:
            for name in ("model.joblib", "code"):
                tar.add(Path(args.model_dir) / name, arcname=name)
    print("model saved to", args.model_dir)
