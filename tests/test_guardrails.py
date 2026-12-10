import pytest

from guardrails import check_guardrails, validate_approval


BASE_TICKET = {
    "description": "Synthetic account enquiry",
    "category": "other",
    "priority": "P4",
    "confidence": 0.9,
    "resolution": "Please review the account details. [KB001]",
    "relevance_score": 0.8,
    "citations": ["KB001"],
    "financial_action_required": False,
}


def test_normal_ticket_does_not_escalate():
    assert check_guardrails(BASE_TICKET) == {
        "escalation_required": False,
        "escalation_reason": None,
        "human_approval_required": False,
        "approval_status": "not_required",
        "abstain": False,
        "status": "pending",
    }


def test_relevance_at_threshold_does_not_trigger_abstention():
    result = check_guardrails({**BASE_TICKET, "relevance_score": 0.25})

    assert result["abstain"] is False
    assert result["escalation_required"] is False


def test_confidence_at_threshold_does_not_trigger_escalation():
    result = check_guardrails({**BASE_TICKET, "confidence": 0.60})

    assert result["escalation_required"] is False
    assert result["abstain"] is False


@pytest.mark.parametrize(
    "updates",
    [
        {"relevance_score": 0.249},
        {"relevance_score": None},
        {"citations": []},
        {"citations": None},
        {"resolution": "INSUFFICIENT_KNOWLEDGE"},
    ],
)
def test_insufficient_evidence_abstains_and_escalates(updates):
    result = check_guardrails({**BASE_TICKET, **updates})

    assert result["abstain"] is True
    assert result["escalation_required"] is True
    assert result["status"] == "escalated"


def test_p1_always_escalates():
    result = check_guardrails({**BASE_TICKET, "priority": "P1"})

    assert result["escalation_required"] is True
    assert result["status"] == "escalated"
    assert result["abstain"] is False


def test_low_confidence_escalates_without_abstaining():
    result = check_guardrails({**BASE_TICKET, "confidence": 0.59})

    assert result["escalation_required"] is True
    assert "confidence" in result["escalation_reason"].lower()
    assert result["abstain"] is False


@pytest.mark.parametrize(
    "text",
    [
        "Issue mentions REFUND",
        "Please process a reversal",
        "The team may reverse this payment",
        "provisional credit may be considered",
        "balance adjustment needs review",
        "credit the customer after approval",
    ],
)
def test_financial_keywords_require_admin_approval(text):
    result = check_guardrails({**BASE_TICKET, "resolution": text})

    assert result["human_approval_required"] is True
    assert result["approval_status"] == "pending"
    assert result["escalation_required"] is True
    assert result["status"] == "escalated"
    assert "approval" in result["escalation_reason"].lower()


def test_generator_financial_flag_is_honored():
    result = check_guardrails({**BASE_TICKET, "financial_action_required": True})

    assert result["human_approval_required"] is True
    assert result["approval_status"] == "pending"


@pytest.mark.parametrize("value", [None, 1, "true", [], {}])
def test_invalid_financial_action_flag_raises_value_error(value):
    with pytest.raises(ValueError, match="financial_action_required"):
        check_guardrails({**BASE_TICKET, "financial_action_required": value})


@pytest.mark.parametrize(
    "field,value",
    [("description", None), ("description", ["refund"]), ("resolution", None), ("resolution", {"text": "refund"})],
)
def test_invalid_description_or_resolution_type_raises_value_error(field, value):
    with pytest.raises(ValueError, match=field):
        check_guardrails({**BASE_TICKET, field: value})


def test_financial_keyword_in_description_is_detected():
    result = check_guardrails({**BASE_TICKET, "description": "Customer asks about refund"})

    assert result["human_approval_required"] is True


def test_multiple_reasons_are_combined():
    result = check_guardrails(
        {
            **BASE_TICKET,
            "priority": "P1",
            "relevance_score": 0.1,
            "citations": [],
            "resolution": "Process a refund",
        }
    )

    assert result["escalation_required"] is True
    assert result["abstain"] is True
    assert result["escalation_reason"].count(";") >= 3


def test_admin_can_approve_ticket_waiting_for_approval():
    ticket = {"human_approval_required": True, "approval_status": "pending"}

    assert validate_approval(ticket, "approved", "admin") == {
        "approval_status": "approved",
        "status": "in_progress",
    }


def test_admin_can_reject_ticket_and_leave_it_escalated():
    ticket = {"human_approval_required": True, "approval_status": "pending"}

    assert validate_approval(ticket, "rejected", "admin") == {
        "approval_status": "rejected",
        "status": "escalated",
    }


@pytest.mark.parametrize(
    "ticket,decision,role",
    [
        ({"human_approval_required": True, "approval_status": "pending"}, "approved", "agent"),
        ({"human_approval_required": True, "approval_status": "pending"}, "rejected", "agent"),
        ({"human_approval_required": True, "approval_status": "approved"}, "approved", "admin"),
        ({"human_approval_required": False, "approval_status": "pending"}, "approved", "admin"),
        ({"human_approval_required": True, "approval_status": "pending"}, "resolved", "admin"),
        ({"human_approval_required": True, "approval_status": "pending"}, [], "admin"),
    ],
)
def test_unauthorized_or_invalid_approval_is_rejected(ticket, decision, role):
    with pytest.raises(ValueError):
        validate_approval(ticket, decision, role)


def test_check_guardrails_does_not_modify_input_dictionary():
    ticket = {**BASE_TICKET, "metadata": {"source": "synthetic"}}
    original = {**ticket, "metadata": dict(ticket["metadata"])}

    check_guardrails(ticket)

    assert ticket == original
