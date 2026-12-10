"""Main public RAG function (Member 4).

This module does not import the ML classifier or the priority engine.
"""
import os
from pathlib import Path

from analyzer import analyze_query
from generator import INSUFFICIENT_KNOWLEDGE, generate_draft
from retriever import retrieve_documents

DEFAULT_MIN_RELEVANCE = 0.25


def _min_relevance() -> float:
    """Read MIN_RELEVANCE from the environment (default 0.25)."""
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
    try:
        value = float(os.getenv("MIN_RELEVANCE", DEFAULT_MIN_RELEVANCE))
    except ValueError:
        return DEFAULT_MIN_RELEVANCE
    return value if 0.0 <= value <= 1.0 else DEFAULT_MIN_RELEVANCE


def _insufficient(score: float) -> dict:
    return {
        "resolution": INSUFFICIENT_KNOWLEDGE,
        "relevance_score": score,
        "citations": [],
        "financial_action_required": False,
    }


def generate_resolution(ticket: dict) -> dict:
    """Return a grounded resolution draft for a classified ticket.

    Output keys: resolution, relevance_score, citations, financial_action_required.
    Raises ValueError if the ticket has no description.
    """
    query = analyze_query(ticket)
    documents = retrieve_documents(query, top_k=3)

    # The ticket's relevance score is the highest similarity found (0.0 if none).
    score = float(max((d["relevance_score"] for d in documents), default=0.0))

    threshold = _min_relevance()
    usable = [d for d in documents if d["relevance_score"] >= threshold]
    if not usable:
        return _insufficient(score)  # the LLM is not called

    draft = generate_draft(ticket, usable)
    if draft["resolution"] == INSUFFICIENT_KNOWLEDGE or not draft["citations"]:
        return _insufficient(score)

    return {
        "resolution": draft["resolution"],
        "relevance_score": score,
        "citations": list(draft["citations"]),
        "financial_action_required": bool(draft["financial_action_required"]),
    }
