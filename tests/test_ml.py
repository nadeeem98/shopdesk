import json
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

import inference
from local_gate_test import run
from train import train

ROOT = Path(__file__).resolve().parents[1]


def test_good_model_passes_gate():
    assert run(corrupt_labels=False)["gate"]["passed"] == 1


def test_bad_model_is_blocked_with_reasons():
    gate = run(corrupt_labels=True)["gate"]
    assert gate["passed"] == 0 and gate["reasons"]


def test_no_test_message_is_in_training_data():
    lines = [set((ROOT / f"data/{n}.csv").read_text().splitlines()[1:]) for n in ("train", "test")]
    assert not lines[0] & lines[1]


def test_evaluate_script_reads_the_archive_sagemaker_gives_it(tmp_path):
    train(ROOT / "data/train.csv", tmp_path / "m")
    (tmp_path / "in").mkdir()
    with tarfile.open(tmp_path / "in/model.tar.gz", "w:gz") as tar:
        tar.add(tmp_path / "m/model.joblib", arcname="model.joblib")
        tar.add(tmp_path / "m/code", arcname="code")
    subprocess.run([sys.executable, str(ROOT / "ml/evaluate.py"), "--model-dir", str(tmp_path / "in"),
                    "--test-csv", str(ROOT / "data/test.csv"), "--out", str(tmp_path / "out")], check=True)
    assert json.loads((tmp_path / "out/evaluation.json").read_text())["gate"]["passed"] == 1


def test_serving_code(tmp_path):
    train(ROOT / "data/train.csv", tmp_path)
    model = inference.model_fn(tmp_path)
    text = inference.input_fn(json.dumps({"text": "I forgot my password"}), "application/json")
    body, _ = inference.output_fn(inference.predict_fn(text, model), "application/json")
    assert json.loads(body)["category"] == "account"
    with pytest.raises(ValueError):
        inference.input_fn(json.dumps({"text": ""}), "application/json")
