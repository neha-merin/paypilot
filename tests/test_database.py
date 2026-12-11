"""Independent unit tests for PayPilot SQLite database layer (Member 5)."""

import pytest

import database


def _sample_ticket(
    ticket_id: str = "550e8400-e29b-41d4-a716-446655440000",
    user_id: int = 1,
    status: str = "escalated",
    approval_status: str = "pending",
    human_approval_required: bool = True,
) -> dict:
    return {
        "ticket_id": ticket_id,
        "user_id": user_id,
        "description": "Unauthorized debit card transaction",
        "amount": 5000,
        "currency": "INR",
        "masked_card": "************1111",
        "affected_users": 1,
        "service_down": False,
        "created_at": "2026-12-10T15:30:00Z",
        "category": "card_fraud",
        "confidence": 0.92,
        "priority": "P2",
        "sla_hours": 4,
        "sla_deadline": "2026-12-10T19:30:00Z",
        "priority_reason": "P2: category is card_fraud",
        "resolution": "Forward to dispute investigation team. [KB001]",
        "relevance_score": 0.85,
        "citations": ["KB001"],
        "financial_action_required": True,
        "escalation_required": True,
        "escalation_reason": "Financial action requires human approval",
        "human_approval_required": human_approval_required,
        "approval_status": approval_status,
        "abstain": False,
        "status": status,
        "resolved_at": None,
    }


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_paypilot.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    database.init_db()
    return db_file


def test_user_persistence_and_role_updates(temp_db):
    user_id = database.create_user(
        "Sample User", "  Agent@Example.com ", "hashed_pw_123"
    )
    assert isinstance(user_id, int)
    assert user_id > 0

    fetched_by_email = database.get_user_by_email("AGENT@example.com")
    assert fetched_by_email is not None
    assert fetched_by_email["user_id"] == user_id
    assert fetched_by_email["email"] == "agent@example.com"
    assert fetched_by_email["role"] == "agent"
    assert fetched_by_email["password_hash"] == "hashed_pw_123"
    assert fetched_by_email["created_at"].endswith("Z")

    fetched_by_id = database.get_user_by_id(user_id)
    assert fetched_by_id == fetched_by_email

    with pytest.raises(ValueError):
        database.create_user("Duplicate", "agent@example.com", "another_hash")

    assert database.set_user_role("  AGENT@EXAMPLE.COM ", "admin") is True
    assert database.get_user_by_id(user_id)["role"] == "admin"
    assert database.set_user_role("missing@example.com", "admin") is False


def test_ticket_persistence_boolean_and_citation_roundtrip(temp_db):
    ticket = _sample_ticket()
    save_res = database.save_ticket(ticket)
    assert save_res == {
        "success": True,
        "ticket_id": ticket["ticket_id"],
        "message": "Ticket saved successfully",
    }

    loaded = database.get_ticket(ticket["ticket_id"])
    assert loaded == ticket
    assert loaded["service_down"] is False
    assert loaded["financial_action_required"] is True
    assert loaded["escalation_required"] is True
    assert loaded["human_approval_required"] is True
    assert loaded["abstain"] is False
    assert loaded["citations"] == ["KB001"]

    second = _sample_ticket(
        ticket_id="660e8400-e29b-41d4-a716-446655440001",
        user_id=2,
        status="pending",
        approval_status="not_required",
        human_approval_required=False,
    )
    second["created_at"] = "2026-12-10T16:00:00Z"
    database.save_ticket(second)

    all_tickets = database.get_all_tickets()
    assert len(all_tickets) == 2
    assert all_tickets[0]["ticket_id"] == second["ticket_id"]
    assert database.get_ticket("non-existent-id") is None


def test_ticket_status_approval_and_audit_logs(temp_db):
    ticket = _sample_ticket()
    database.save_ticket(ticket)

    assert database.update_ticket_approval(
        ticket["ticket_id"], "approved", "in_progress"
    ) is True
    after_approval = database.get_ticket(ticket["ticket_id"])
    assert after_approval["approval_status"] == "approved"
    assert after_approval["status"] == "in_progress"
    assert after_approval["resolved_at"] is None

    assert database.update_ticket_status(ticket["ticket_id"], "resolved") is True
    after_resolve = database.get_ticket(ticket["ticket_id"])
    assert after_resolve["status"] == "resolved"
    assert after_resolve["resolved_at"] is not None
    assert after_resolve["resolved_at"].endswith("Z")

    assert database.update_ticket_status("missing-id", "resolved") is False

    log_id = database.add_audit_log(
        ticket["ticket_id"], 1, "ticket_resolved", "Completed after approval"
    )
    assert isinstance(log_id, int)
    logs = database.get_audit_logs(ticket["ticket_id"])
    assert len(logs) == 1
    assert logs[0]["action"] == "ticket_resolved"
    assert logs[0]["details"] == "Completed after approval"
    assert logs[0]["timestamp"].endswith("Z")
