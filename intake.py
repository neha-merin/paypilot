"""Validation and sanitization for incoming payment support tickets."""

import math
import re
import uuid
from datetime import datetime, timezone

_PAN_PATTERN = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_CVV_PATTERN = re.compile(
    r"\b(?:cvv2?|cvc2?|security\s+code|card\s+security\s+code)"
    r"\b\s*(?:(?:is|:|=|-)\s*)?\d{3,4}\b",
    re.IGNORECASE,
)


def _mask_digits(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if not digits:
        return ""
    if 13 <= len(digits) <= 19:
        return "*" * (len(digits) - 4) + digits[-4:]
    return "*" * len(digits)


def _sanitize_description(description: str) -> str:
    without_cvv = _CVV_PATTERN.sub("[removed]", description)
    return _PAN_PATTERN.sub(lambda match: _mask_digits(match.group()), without_cvv).strip()


def _number(data: dict, key: str, default: int = 0) -> int | float:
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a non-negative number")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{key} must be a non-negative number")
    return value


def sanitize_ticket(data: dict, user_id: int) -> dict:
    """Validate a ticket and return only the approved, non-sensitive fields."""
    if not isinstance(data, dict):
        raise ValueError("Ticket data must be an object")
    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id < 1:
        raise ValueError("user_id must be a positive integer")

    description = data.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("description is required")
    sanitized_description = _sanitize_description(description)
    if not sanitized_description:
        raise ValueError("description is required")

    amount = _number(data, "amount", default=0)

    currency = data.get("currency", "INR")
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency.strip()):
        raise ValueError("currency must be a three-letter currency code")
    currency = currency.strip().upper()

    affected_users = data.get("affected_users", 1)
    if (
        isinstance(affected_users, bool)
        or not isinstance(affected_users, int)
        or affected_users < 0
    ):
        raise ValueError("affected_users must be a non-negative integer")

    service_down = data.get("service_down", False)
    if not isinstance(service_down, bool):
        raise ValueError("service_down must be a boolean")

    card_number = data.get("card_number")
    masked_card = None
    if card_number is not None:
        if isinstance(card_number, bool) or not isinstance(card_number, (str, int)):
            raise ValueError("card_number must be a string or integer")
        masked_digits = _mask_digits(str(card_number))
        masked_card = masked_digits or None

    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )
    return {
        "ticket_id": str(uuid.uuid4()),
        "user_id": user_id,
        "description": sanitized_description,
        "amount": amount,
        "currency": currency,
        "masked_card": masked_card,
        "affected_users": affected_users,
        "service_down": service_down,
        "created_at": created_at,
    }
