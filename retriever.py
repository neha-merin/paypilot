"""TF-IDF knowledge retrieval for the RAG pipeline (Member 4).

This vectorizer is built from the knowledge base and is separate from the
classification vectorizer in models/vectorizer.pkl. It never touches that file.
"""
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

KB_PATH = Path(__file__).resolve().parent / "data" / "knowledge_base.json"

_index = None  # (documents, vectorizer, matrix), built on first use


def reset_index() -> None:
    """Forget the cached index so the next search reloads the knowledge base."""
    global _index
    _index = None


def _load_documents() -> list:
    with open(KB_PATH, encoding="utf-8") as file:
        return json.load(file)


def _get_index():
    """Build the TF-IDF index the first time it is needed (not at import)."""
    global _index
    if _index is None:
        documents = _load_documents()
        if not documents:
            _index = ([], None, None)
        else:
            texts = [doc["title"] + " " + doc["content"] for doc in documents]
            vectorizer = TfidfVectorizer(
                stop_words="english", ngram_range=(1, 2), sublinear_tf=True
            )
            matrix = vectorizer.fit_transform(texts)
            _index = (documents, vectorizer, matrix)
    return _index


def retrieve_documents(query: str, top_k: int = 3) -> list:
    """Return up to top_k documents ranked by cosine similarity to the query.

    Each result has the knowledge base fields plus a native float relevance_score.
    Documents with no similarity at all (score 0) are not returned.
    Raises ValueError for an empty query or an invalid top_k.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
        raise ValueError("top_k must be a positive integer")

    documents, vectorizer, matrix = _get_index()
    if vectorizer is None:
        return []

    scores = cosine_similarity(vectorizer.transform([query]), matrix)[0]
    ranked = sorted(range(len(documents)), key=lambda i: (-scores[i], i))

    results = []
    for i in ranked[:top_k]:
        score = round(float(scores[i]), 4)
        if score <= 0.0:
            continue
        doc = dict(documents[i])
        doc["relevance_score"] = score
        results.append(doc)
    return results
