"""Safety checks and human approval validation for PayPilot tickets.

This module records decisions only. It never performs or initiates a payment,
refund, credit, reversal, or other financial transaction.
"""

import math


MIN_RELEVANCE = 0.25
MIN_CONFIDENCE = 0.60

_FINANCIAL_KEYWORDS = (
    "refund",
    "reversal",
    "reverse",
    "provisional credit",
    "balance adjustment",
    "credit the customer",
)


def _valid_score(value: object) -> float | None:
    """Return a finite score in [0, 1], or None for missing/invalid input."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    score = float(value)
    if not math.isfinite(score) or not 0 <= score <= 1:
        return None
    return score


def _optional_text(ticket: dict, field: str) -> str:
    """Return optional ticket text, rejecting malformed supplied values."""
    value = ticket.get(field, "")
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    return value


def check_guardrails(ticket: dict) -> dict:
    """Check confidence, evidence, priority, and proposed financial actions."""
    if not isinstance(ticket, dict):
        raise ValueError("ticket must be a dictionary")

    reasons = []
    abstain = False

    relevance = _valid_score(ticket.get("relevance_score"))
    if relevance is None or relevance < MIN_RELEVANCE:
        abstain = True
        reasons.append("Knowledge relevance is below the minimum threshold")

    citations = ticket.get("citations")
    if not isinstance(citations, list) or not citations or any(
        not isinstance(citation, str) or not citation.strip() for citation in citations
    ):
        abstain = True
        reasons.append("Supporting citations are missing")

    description = _optional_text(ticket, "description")
    resolution = _optional_text(ticket, "resolution")
    financial_flag = ticket.get("financial_action_required", False)
    if not isinstance(financial_flag, bool):
        raise ValueError("financial_action_required must be a boolean")

    if resolution.strip().upper() == "INSUFFICIENT_KNOWLEDGE":
        abstain = True
        reasons.append("Knowledge is insufficient to provide guidance")

    confidence = _valid_score(ticket.get("confidence"))
    if confidence is None or confidence < MIN_CONFIDENCE:
        reasons.append("Classification confidence is below the minimum threshold")

    priority = ticket.get("priority")
    if priority == "P1":
        reasons.append("P1 tickets require human escalation")

    searchable_text = f"{description} {resolution}".casefold()
    contains_financial_keyword = any(
        keyword in searchable_text for keyword in _FINANCIAL_KEYWORDS
    )
    financial_action_required = (
        financial_flag or contains_financial_keyword
    )
    if financial_action_required:
        reasons.append("Financial action requires human approval")

    escalation_required = bool(reasons)
    return {
        "escalation_required": escalation_required,
        "escalation_reason": "; ".join(reasons) if reasons else None,
        "human_approval_required": financial_action_required,
        "approval_status": "pending" if financial_action_required else "not_required",
        "abstain": abstain,
        "status": "escalated" if escalation_required else "pending",
    }


def validate_approval(ticket: dict, decision: str, role: str) -> dict:
    """Validate and return the status fields for an administrator's decision."""
    if not isinstance(ticket, dict):
        raise ValueError("ticket must be a dictionary")
    if role != "admin":
        raise ValueError("Only administrators may record approval decisions")
    if not isinstance(decision, str):
        raise ValueError("decision must be a string")
    if decision not in {"approved", "rejected"}:
        raise ValueError("decision must be 'approved' or 'rejected'")
    if (
        ticket.get("approval_status") != "pending"
        or ticket.get("human_approval_required") is not True
    ):
        raise ValueError("ticket is not awaiting approval")

    if decision == "approved":
        return {"approval_status": "approved", "status": "in_progress"}
    return {"approval_status": "rejected", "status": "escalated"}
