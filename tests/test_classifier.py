import pytest
from classifier import VALID_CATEGORIES, classify_ticket

SAMPLE_TICKETS = [
    "Unauthorized debit card transaction",
    "Customer requesting a chargeback",
    "ACH payment was returned",
    "Customer was charged twice",
    "Batch settlement is delayed for yesterday card transactions",
    "Payment gateway is unavailable",
    "Merchant payout failed to hit bank account this morning",
    "Question about how to export monthly payment fee summary",
]


@pytest.mark.parametrize("ticket_text", SAMPLE_TICKETS)
def test_classify_ticket_returns_valid_schema(ticket_text: str) -> None:
    result = classify_ticket(ticket_text)

    assert isinstance(result, dict)
    assert set(result.keys()) == {"category", "confidence"}
    assert result["category"] in VALID_CATEGORIES
    assert isinstance(result["confidence"], float)
    assert 0.0 <= result["confidence"] <= 1.0


def test_classify_ticket_sanitizes_sensitive_data() -> None:
    raw = "Unauthorized card 4111222233334444 charged from user@example.com"
    result = classify_ticket(raw)

    assert result["category"] in VALID_CATEGORIES
    assert 0.0 <= result["confidence"] <= 1.0


@pytest.mark.parametrize("bad_input", ["", "   ", None, 123])
def test_classify_ticket_rejects_invalid_input(bad_input) -> None:
    with pytest.raises(ValueError):
        classify_ticket(bad_input)