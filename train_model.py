from pathlib import Path
import re
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split

VALID_CATEGORIES = [
    "ach_return",
    "billing_error",
    "card_fraud",
    "chargeback",
    "gateway_failure",
    "other",
    "payout_issue",
    "settlement_issue",
]


def sanitize_text(text: str) -> str:
    text = str(text)
    text = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "[REDACTED_EMAIL]", text)
    text = re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED_CARD]", text)
    text = re.sub(r"\b\d{8,17}\b", "[REDACTED_ACCT]", text)
    return re.sub(r"\s+", " ", text).strip()


def main() -> None:
    data_path = Path("data/dataset.csv")
    models_dir = Path("models")
    models_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(data_path)
    df = df.dropna(subset=["description", "category"]).copy()
    df["description"] = df["description"].map(sanitize_text)
    df["category"] = df["category"].astype(str).str.strip()
    df = df[df["description"] != ""]
    df = df[df["category"].isin(VALID_CATEGORIES)]
    df = df.drop_duplicates(subset=["description"]).reset_index(drop=True)

    stratify_arg = df["category"] if df["category"].value_counts().min() >= 2 else None
    X_train, X_test, y_train, y_test = train_test_split(
        df["description"],
        df["category"],
        test_size=0.2,
        random_state=42,
        stratify=stratify_arg,
    )

    vectorizer = TfidfVectorizer(
        lowercase=True,
        stop_words="english",
        ngram_range=(1, 2),
        max_features=5000,
        sublinear_tf=True,
    )
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)

    model = LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42,
    )
    model.fit(X_train_vec, y_train)

    y_pred = model.predict(X_test_vec)

    print("Dataset size:", len(df), "| Train:", len(X_train), "| Test:", len(X_test))
    print("Accuracy:", round(accuracy_score(y_test, y_pred), 4))
    print(
        "Precision (weighted):",
        round(precision_score(y_test, y_pred, average="weighted", zero_division=0), 4),
    )
    print(
        "Recall (weighted):",
        round(recall_score(y_test, y_pred, average="weighted", zero_division=0), 4),
    )
    print(
        "F1-score (weighted):",
        round(f1_score(y_test, y_pred, average="weighted", zero_division=0), 4),
    )
    print(
        "\nClassification Report:\n",
        classification_report(y_test, y_pred, zero_division=0),
    )
    print(
        "Confusion Matrix (rows=true, cols=pred):\n",
        confusion_matrix(y_test, y_pred, labels=VALID_CATEGORIES),
    )

    joblib.dump(model, models_dir / "model.pkl")
    joblib.dump(vectorizer, models_dir / "vectorizer.pkl")
    print("\nSaved models/model.pkl and models/vectorizer.pkl")


if __name__ == "__main__":
    main()