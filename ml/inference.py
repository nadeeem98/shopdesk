"""Serving code that the SageMaker scikit-learn container loads."""
import json
from pathlib import Path

import joblib

MAX_CHARS = 2000


def model_fn(model_dir):
    return joblib.load(Path(model_dir) / "model.joblib")


def input_fn(body, content_type):
    if not content_type.startswith("application/json"):
        raise ValueError("Content type must be application/json")
    text = json.loads(body).get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_CHARS:
        raise ValueError("'text' must be a non-empty string of at most 2000 characters")
    return text


def predict_fn(text, model):
    scores = model.predict_proba([text])[0]
    best = scores.argmax()
    return {"category": str(model.classes_[best]), "confidence": round(float(scores[best]), 4)}


def output_fn(prediction, accept):
    return json.dumps(prediction), "application/json"
