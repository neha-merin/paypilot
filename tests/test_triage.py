import pytest
from copy import deepcopy

from triage import assign_priority


BASE_TICKET = {
    "description": "Synthetic payment support ticket",
    "category": "other",
    "confidence": 0.9,
    "amount": 100,
    "currency": "INR",
    "affected_users": 1,
    "service_down": False,
    "created_at": "2026-12-10T15:30:00Z",
}


@pytest.mark.parametrize(
    ("updates", "priority", "sla_hours"),
    [
        ({"service_down": True}, "P1", 1),
        ({"affected_users": 100}, "P1", 1),
        ({"category": "card_fraud"}, "P2", 4),
        ({"category": "chargeback"}, "P2", 4),
        ({"affected_users": 10}, "P2", 4),
        ({"currency": "INR", "amount": 50000}, "P2", 4),
        ({"category": "ach_return"}, "P3", 12),
        ({"category": "billing_error"}, "P3", 12),
        ({"category": "settlement_issue"}, "P3", 12),
        ({"category": "gateway_failure"}, "P3", 12),
        ({"category": "payout_issue"}, "P3", 12),
        ({"category": "other"}, "P4", 24),
        # Earlier P1 criteria take precedence over P2 criteria.
        ({"service_down": True, "category": "card_fraud"}, "P1", 1),
    ],
)
def test_priority_rules(updates, priority, sla_hours):
    ticket = {**BASE_TICKET, **updates}
    result = assign_priority(ticket)

    assert result["priority"] == priority
    assert result["sla_hours"] == sla_hours
    assert set(result) == {"priority", "sla_hours", "sla_deadline", "priority_reason"}


def test_sla_deadline_normalizes_offset_to_utc():
    ticket = {**BASE_TICKET, "created_at": "2026-12-10T21:00:00+05:30"}

    result = assign_priority(ticket)

    assert result["sla_deadline"] == "2026-12-11T15:30:00Z"


@pytest.mark.parametrize(
    ("updates", "expected_priority", "expected_deadline"),
    [
        ({"service_down": True}, "P1", "2026-12-10T16:30:00Z"),
        ({"category": "card_fraud"}, "P2", "2026-12-10T19:30:00Z"),
        ({"category": "ach_return"}, "P3", "2026-12-11T03:30:00Z"),
        ({"category": "other"}, "P4", "2026-12-11T15:30:00Z"),
    ],
)
def test_sla_deadline_is_utc_z_format_for_each_priority(
    updates, expected_priority, expected_deadline
):
    result = assign_priority({**BASE_TICKET, **updates})

    assert result["priority"] == expected_priority
    assert result["sla_deadline"] == expected_deadline
    assert result["sla_deadline"].endswith("Z")


@pytest.mark.parametrize(
    ("updates", "expected_priority", "reason_fragments"),
    [
        ({"currency": "INR", "amount": 50000}, "P2", ("INR", "50000")),
        ({"currency": "USD", "amount": 50000}, "P4", ("P4",)),
        (
            {"service_down": True, "affected_users": 100, "category": "card_fraud"},
            "P1",
            ("service_down", "100 users"),
        ),
        (
            {"affected_users": 10, "category": "chargeback", "amount": 50000},
            "P2",
            ("chargeback", "10 users", "INR"),
        ),
    ],
)
def test_priority_overlap_precedence_and_specific_reason(updates, expected_priority, reason_fragments):
    result = assign_priority({**BASE_TICKET, **updates})

    assert result["priority"] == expected_priority
    for fragment in reason_fragments:
        assert fragment in result["priority_reason"]


def test_assign_priority_does_not_modify_input_dictionary():
    ticket = {**BASE_TICKET, "metadata": {"source": "synthetic"}}
    original = deepcopy(ticket)

    assign_priority(ticket)

    assert ticket == original


@pytest.mark.parametrize(
    "field,value",
    [
        ("created_at", None),
        ("created_at", "2026-12-10T15:30:00"),
        ("affected_users", -1),
        ("affected_users", True),
        ("amount", float("nan")),
        ("service_down", "false"),
    ],
)
def test_invalid_inputs_raise_value_error(field, value):
    ticket = {**BASE_TICKET, field: value}

    with pytest.raises(ValueError):
        assign_priority(ticket)


def test_missing_optional_fields_use_safe_defaults():
    ticket = {"created_at": "2026-12-10T15:30:00Z"}

    result = assign_priority(ticket)

    assert result["priority"] == "P4"
