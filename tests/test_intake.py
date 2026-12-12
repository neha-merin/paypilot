import re
import uuid
from datetime import datetime

import pytest

from intake import sanitize_ticket


BASE_TICKET = {
    "description": "Unauthorized debit card transaction",
    "amount": 5000,
    "currency": "INR",
    "affected_users": 1,
    "service_down": False,
}


def test_ticket_is_normalized_and_uses_backend_identity_and_identifiers():
    ticket = sanitize_ticket(
        {
            **BASE_TICKET,
            "currency": " inr ",
            "user_id": 999,
            "ticket_id": "user-supplied",
            "created_at": "user-supplied",
            "extra": "discard this",
        },
        user_id=7,
    )

    assert ticket["user_id"] == 7
    assert ticket["currency"] == "INR"
    assert uuid.UUID(ticket["ticket_id"])
    assert ticket["created_at"].endswith("Z")
    assert datetime.fromisoformat(ticket["created_at"].replace("Z", "+00:00"))
    assert set(ticket) == {
        "ticket_id",
        "user_id",
        "description",
        "amount",
        "currency",
        "masked_card",
        "affected_users",
        "service_down",
        "created_at",
    }


def test_full_card_number_and_cvv_are_never_returned():
    card_number = "4111-1111-1111-1111"
    ticket = sanitize_ticket(
        {
            **BASE_TICKET,
            "description": (
                "Card 4111 1111 1111 1111 reported; CVV: 123 needs removal"
            ),
            "card_number": card_number,
            "cvv": "123",
        },
        user_id=1,
    )

    assert ticket["masked_card"] == "************1111"
    assert "4111 1111 1111 1111" not in ticket["description"]
    assert "123" not in ticket["description"]
    assert "cvv" not in ticket["description"].lower()
    assert card_number not in str(ticket)
    assert "cvv" not in ticket
    assert "card_number" not in ticket


def test_card_number_is_null_when_not_supplied():
    ticket = sanitize_ticket(BASE_TICKET, user_id=1)

    assert ticket["masked_card"] is None


@pytest.mark.parametrize(
    "updates",
    [
        {"description": ""},
        {"description": "  "},
        {"description": None},
        {"amount": -1},
        {"amount": True},
        {"amount": float("inf")},
        {"currency": "US"},
        {"currency": "US1"},
        {"affected_users": -1},
        {"affected_users": 1.5},
        {"affected_users": True},
        {"service_down": "false"},
    ],
)
def test_invalid_ticket_fields_are_rejected(updates):
    with pytest.raises(ValueError):
        sanitize_ticket({**BASE_TICKET, **updates}, user_id=1)


def test_missing_optional_fields_use_specified_defaults():
    ticket = sanitize_ticket({"description": "Account enquiry"}, user_id=3)

    assert ticket["amount"] == 0
    assert ticket["currency"] == "INR"
    assert ticket["affected_users"] == 1
    assert ticket["service_down"] is False


def test_invalid_user_identity_is_rejected():
    with pytest.raises(ValueError, match="user_id"):
        sanitize_ticket(BASE_TICKET, user_id=0)


def test_sanitized_description_masks_multiple_pan_formats():
    ticket = sanitize_ticket(
        {
            **BASE_TICKET,
            "description": "PAN 4111111111111111; other card 5555-5555-5555-4444",
        },
        user_id=1,
    )

    assert re.search(r"\b\d{13,19}\b", ticket["description"]) is None
    assert "************1111" in ticket["description"]
    assert "************4444" in ticket["description"]
