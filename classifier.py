from functools import lru_cache
from pathlib import Path
import re
import joblib

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "model.pkl"
VECTORIZER_PATH = BASE_DIR / "models" / "vectorizer.pkl"

VALID_CATEGORIES = {
    "card_fraud",
    "chargeback",
    "ach_return",
    "billing_error",
    "settlement_issue",
    "gateway_failure",
    "payout_issue",
    "other",
}


def sanitize_description(description: str) -> str:
    if not isinstance(description, str) or not description.strip():
        raise ValueError("description must be a non-empty string.")
    cleaned = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "[REDACTED_EMAIL]", description)
    cleaned = re.sub(r"\b(?:\+?\d[\d\s\-().]{7,}\d)\b", "[REDACTED_PHONE]", cleaned)
    cleaned = re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED_CARD]", cleaned)
    cleaned = re.sub(r"\b\d{8,17}\b", "[REDACTED_ACCT]", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


@lru_cache(maxsize=1)
def _load_artifacts(
    model_path: Path = MODEL_PATH, vectorizer_path: Path = VECTORIZER_PATH
):
    if not model_path.exists() or not vectorizer_path.exists():
        raise FileNotFoundError(
            "Trained artifacts not found. Run train_model.py first to generate models/model.pkl and models/vectorizer.pkl."
        )
    return joblib.load(model_path), joblib.load(vectorizer_path)


def classify_ticket(description: str) -> dict:
    sanitized = sanitize_description(description)
    model, vectorizer = _load_artifacts()

    features = vectorizer.transform([sanitized])
    probabilities = model.predict_proba(features)[0]
    best_idx = int(probabilities.argmax())
    confidence = float(probabilities[best_idx])
    confidence = max(0.0, min(1.0, confidence))

    return {
        "category": str(model.classes_[best_idx]),
        "confidence": round(confidence, 4),
    }


if __name__ == "__main__":
    sample = "Unauthorized debit card transaction"
    print(classify_ticket(sample))