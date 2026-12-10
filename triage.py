"""Deterministic priority and internal SLA assignment for PayPilot tickets."""

from datetime import datetime, timedelta, timezone
import math


_P3_CATEGORIES = {
    "ach_return",
    "billing_error",
    "settlement_issue",
    "gateway_failure",
    "payout_issue",
}


def _non_negative_number(value: object, field: str) -> float:
    """Return a finite non-negative number, rejecting booleans and bad values."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a non-negative number")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be a non-negative number")
    return number


def _created_at_utc(value: object) -> datetime:
    """Parse an ISO 8601 timestamp with an explicit timezone and normalize UTC."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("created_at must be a timezone-aware ISO 8601 timestamp")
    timestamp = value.strip()
    if timestamp.endswith("Z"):
        timestamp = timestamp[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(timestamp)
    except ValueError as exc:
        raise ValueError("created_at must be a timezone-aware ISO 8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("created_at must include a timezone")
    return parsed.astimezone(timezone.utc)


def assign_priority(ticket: dict) -> dict:
    """Assign a deterministic priority and internal SLA from ticket fields."""
    if not isinstance(ticket, dict):
        raise ValueError("ticket must be a dictionary")

    category = ticket.get("category", "other")
    if not isinstance(category, str):
        raise ValueError("category must be a string")
    category = category.strip().lower()

    service_down = ticket.get("service_down", False)
    if not isinstance(service_down, bool):
        raise ValueError("service_down must be a boolean")

    affected_users = ticket.get("affected_users", 1)
    if isinstance(affected_users, bool) or not isinstance(affected_users, int) or affected_users < 0:
        raise ValueError("affected_users must be a non-negative integer")

    amount = _non_negative_number(ticket.get("amount", 0), "amount")
    currency = ticket.get("currency", "INR")
    if not isinstance(currency, str):
        raise ValueError("currency must be a string")
    currency = currency.strip().upper()
    created_at = _created_at_utc(ticket.get("created_at"))

    # Rule order is significant: the first matching rule takes precedence.
    if service_down or affected_users >= 100:
        priority, sla_hours = "P1", 1
        triggers = []
        if service_down:
            triggers.append("service_down is true")
        if affected_users >= 100:
            triggers.append("at least 100 users are affected")
        reason = "P1: " + " and ".join(triggers)
    elif (
        category in {"card_fraud", "chargeback"}
        or affected_users >= 10
        or (currency == "INR" and amount >= 50000)
    ):
        priority, sla_hours = "P2", 4
        triggers = []
        if category in {"card_fraud", "chargeback"}:
            triggers.append(f"category is {category}")
        if affected_users >= 10:
            triggers.append("at least 10 users are affected")
        if currency == "INR" and amount >= 50000:
            triggers.append("INR amount is at least 50000")
        reason = "P2: " + " and ".join(triggers)
    elif category in _P3_CATEGORIES:
        priority, sla_hours = "P3", 12
        reason = f"P3: category is {category}"
    else:
        priority, sla_hours = "P4", 24
        reason = "P4: no P1, P2, or P3 rule matched"

    deadline = created_at + timedelta(hours=sla_hours)
    return {
        "priority": priority,
        "sla_hours": sla_hours,
        "sla_deadline": deadline.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "priority_reason": reason,
    }
