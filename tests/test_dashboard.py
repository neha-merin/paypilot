"""Independent unit tests for PayPilot dashboard metrics and Flask backend (Member 5)."""

from datetime import datetime, timedelta, timezone

from flask_jwt_extended import create_access_token
import pytest

import app as app_module
import dashboard
import database


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _make_ticket(
    ticket_id: str,
    user_id: int,
    priority: str,
    status: str,
    created_at: datetime,
    sla_hours: int,
    resolved_at: datetime | None = None,
    human_approval_required: bool = False,
    approval_status: str = "not_required",
) -> dict:
    return {
        "ticket_id": ticket_id,
        "user_id": user_id,
        "description": "Test payment issue",
        "amount": 1000,
        "currency": "INR",
        "masked_card": None,
        "affected_users": 1,
        "service_down": priority == "P1",
        "created_at": _iso(created_at),
        "category": "billing_error",
        "confidence": 0.90,
        "priority": priority,
        "sla_hours": sla_hours,
        "sla_deadline": _iso(created_at + timedelta(hours=sla_hours)),
        "priority_reason": f"{priority}: test rule",
        "resolution": "Follow Demo SOP. [KB001]",
        "relevance_score": 0.80,
        "citations": ["KB001"],
        "financial_action_required": human_approval_required,
        "escalation_required": status == "escalated",
        "escalation_reason": "Escalated for review" if status == "escalated" else None,
        "human_approval_required": human_approval_required,
        "approval_status": approval_status,
        "abstain": False,
        "status": status,
        "resolved_at": _iso(resolved_at) if resolved_at else None,
    }


@pytest.fixture
def flask_app(tmp_path, monkeypatch):
    db_file = tmp_path / "test_app.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    application = app_module.create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "JWT_SECRET_KEY": "test-jwt-secret-key-for-pytest-only-32bytes",
        }
    )
    return application


def _auth_header(application, user_id: int) -> dict:
    with application.app_context():
        token = create_access_token(identity=str(user_id))
    return {"Authorization": f"Bearer {token}"}


def test_dashboard_metrics_empty_database(tmp_path, monkeypatch):
    db_file = tmp_path / "empty.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    database.init_db()

    metrics = dashboard.get_dashboard_metrics()
    assert metrics == {
        "total_tickets": 0,
        "resolved_tickets": 0,
        "pending_tickets": 0,
        "in_progress_tickets": 0,
        "escalated_tickets": 0,
        "resolved_last_12h": 0,
        "resolved_last_24h": 0,
        "average_resolution_hours": 0.0,
        "sla_breached_tickets": 0,
        "priority_counts": {"P1": 0, "P2": 0, "P3": 0, "P4": 0},
    }


def test_dashboard_metrics_calculations_utc(tmp_path, monkeypatch):
    db_file = tmp_path / "metrics.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    database.init_db()

    now = datetime.now(timezone.utc)

    # 1. Resolved within 12h, within SLA (2h duration, 4h SLA)
    database.save_ticket(
        _make_ticket(
            "t-1",
            user_id=1,
            priority="P2",
            status="resolved",
            created_at=now - timedelta(hours=4),
            sla_hours=4,
            resolved_at=now - timedelta(hours=2),
        )
    )
    # 2. Resolved 18h ago (within 24h, outside 12h), breached SLA (6h duration, 4h SLA)
    database.save_ticket(
        _make_ticket(
            "t-2",
            user_id=1,
            priority="P2",
            status="resolved",
            created_at=now - timedelta(hours=24),
            sla_hours=4,
            resolved_at=now - timedelta(hours=18),
        )
    )
    # 3. Unresolved pending ticket past SLA (created 3h ago, P1 1h SLA -> breached)
    database.save_ticket(
        _make_ticket(
            "t-3",
            user_id=2,
            priority="P1",
            status="escalated",
            created_at=now - timedelta(hours=3),
            sla_hours=1,
        )
    )
    # 4. Unresolved in_progress within SLA (created 1h ago, P3 12h SLA)
    database.save_ticket(
        _make_ticket(
            "t-4",
            user_id=2,
            priority="P3",
            status="in_progress",
            created_at=now - timedelta(hours=1),
            sla_hours=12,
        )
    )
    # 5. Unresolved pending within SLA (P4 24h SLA)
    database.save_ticket(
        _make_ticket(
            "t-5",
            user_id=2,
            priority="P4",
            status="pending",
            created_at=now - timedelta(hours=2),
            sla_hours=24,
        )
    )

    metrics = dashboard.get_dashboard_metrics()
    assert metrics["total_tickets"] == 5
    assert metrics["resolved_tickets"] == 2
    assert metrics["pending_tickets"] == 1
    assert metrics["in_progress_tickets"] == 1
    assert metrics["escalated_tickets"] == 1
    assert metrics["resolved_last_12h"] == 1
    assert metrics["resolved_last_24h"] == 2
    assert metrics["average_resolution_hours"] == 4.0
    assert metrics["sla_breached_tickets"] == 2
    assert metrics["priority_counts"] == {"P1": 1, "P2": 2, "P3": 1, "P4": 1}


def test_ticket_ownership_and_dashboard_rbac(flask_app):
    with flask_app.app_context():
        agent1_id = database.create_user("Agent One", "a1@example.com", "hash1", "agent")
        agent2_id = database.create_user("Agent Two", "a2@example.com", "hash2", "agent")
        admin_id = database.create_user("Admin User", "admin@example.com", "hash3", "admin")

        now = datetime.now(timezone.utc)
        database.save_ticket(
            _make_ticket("own-1", agent1_id, "P3", "pending", now, 12)
        )
        database.save_ticket(
            _make_ticket("other-2", agent2_id, "P4", "pending", now, 24)
        )

    client = flask_app.test_client()

    # Unauthenticated requests rejected with 401
    assert client.get("/api/tickets").status_code == 401
    assert client.get("/api/dashboard").status_code == 401

    # Agent 1 sees only own ticket
    a1_headers = _auth_header(flask_app, agent1_id)
    res_list = client.get("/api/tickets", headers=a1_headers)
    assert res_list.status_code == 200
    assert [t["ticket_id"] for t in res_list.get_json()["tickets"]] == ["own-1"]

    # Agent 1 cannot open Agent 2's ticket
    assert client.get("/api/tickets/own-1", headers=a1_headers).status_code == 200
    assert client.get("/api/tickets/other-2", headers=a1_headers).status_code == 403

    # Agent cannot access admin dashboard
    assert client.get("/api/dashboard", headers=a1_headers).status_code == 403

    # Admin sees all tickets and dashboard metrics
    admin_headers = _auth_header(flask_app, admin_id)
    admin_list = client.get("/api/tickets", headers=admin_headers)
    assert admin_list.status_code == 200
    assert len(admin_list.get_json()["tickets"]) == 2

    dash_resp = client.get("/api/dashboard", headers=admin_headers)
    assert dash_resp.status_code == 200
    assert dash_resp.get_json()["total_tickets"] == 2


def test_approval_rejection_and_status_guardrails(flask_app):
    with flask_app.app_context():
        agent_id = database.create_user("Agent", "agent@example.com", "hash1", "agent")
        admin_id = database.create_user("Admin", "admin@example.com", "hash2", "admin")

        now = datetime.now(timezone.utc)
        database.save_ticket(
            _make_ticket(
                "fin-1",
                agent_id,
                "P2",
                "escalated",
                now,
                4,
                human_approval_required=True,
                approval_status="pending",
            )
        )
        database.save_ticket(
            _make_ticket(
                "fin-2",
                agent_id,
                "P2",
                "escalated",
                now,
                4,
                human_approval_required=True,
                approval_status="pending",
            )
        )

    client = flask_app.test_client()
    agent_headers = _auth_header(flask_app, agent_id)
    admin_headers = _auth_header(flask_app, admin_id)

    # Agent cannot approve, reject, or update status
    assert (
        client.post("/api/tickets/fin-1/approve", json={}, headers=agent_headers).status_code
        == 403
    )
    assert (
        client.patch(
            "/api/tickets/fin-1/status",
            json={"status": "resolved"},
            headers=agent_headers,
        ).status_code
        == 403
    )

    # Cannot resolve while approval is pending
    conflict = client.patch(
        "/api/tickets/fin-1/status",
        json={"status": "resolved"},
        headers=admin_headers,
    )
    assert conflict.status_code == 409

    # Admin approves fin-1 -> approval_status=approved, status=in_progress
    approve_resp = client.post(
        "/api/tickets/fin-1/approve",
        json={"reason": "Verified dispute"},
        headers=admin_headers,
    )
    assert approve_resp.status_code == 200
    approved_ticket = approve_resp.get_json()["ticket"]
    assert approved_ticket["approval_status"] == "approved"
    assert approved_ticket["status"] == "in_progress"

    # Now admin can resolve fin-1
    resolve_resp = client.patch(
        "/api/tickets/fin-1/status",
        json={"status": "resolved"},
        headers=admin_headers,
    )
    assert resolve_resp.status_code == 200
    assert resolve_resp.get_json()["ticket"]["status"] == "resolved"
    assert resolve_resp.get_json()["ticket"]["resolved_at"] is not None

    # Admin rejects fin-2 -> remains escalated and cannot be resolved
    reject_resp = client.post(
        "/api/tickets/fin-2/reject",
        json={"reason": "Insufficient evidence"},
        headers=admin_headers,
    )
    assert reject_resp.status_code == 200
    rejected_ticket = reject_resp.get_json()["ticket"]
    assert rejected_ticket["approval_status"] == "rejected"
    assert rejected_ticket["status"] == "escalated"

    assert (
        client.patch(
            "/api/tickets/fin-2/status",
            json={"status": "resolved"},
            headers=admin_headers,
        ).status_code
        == 409
    )

    with flask_app.app_context():
        logs = database.get_audit_logs("fin-1")
        actions = [entry["action"] for entry in logs]
        assert actions == ["ticket_approved", "status_updated"]


def test_complete_ticket_processing_pipeline_with_mocks(flask_app, monkeypatch):
    with flask_app.app_context():
        agent_id = database.create_user("Agent", "pipe@example.com", "hash1", "agent")

    def fake_sanitize(data, user_id):
        return {
            "ticket_id": "990e8400-e29b-41d4-a716-446655440099",
            "user_id": user_id,
            "description": data["description"],
            "amount": data.get("amount", 0),
            "currency": data.get("currency", "INR"),
            "masked_card": None,
            "affected_users": data.get("affected_users", 1),
            "service_down": bool(data.get("service_down", False)),
            "created_at": "2026-12-10T15:30:00Z",
        }

    def fake_classify(description):
        return {"category": "card_fraud", "confidence": 0.91}

    def fake_rag(ticket):
        return {
            "resolution": "Forward to dispute team and prepare refund review. [KB001]",
            "relevance_score": 0.85,
            "citations": ["KB001"],
            "financial_action_required": True,
        }

    monkeypatch.setattr(app_module, "sanitize_ticket", fake_sanitize)
    monkeypatch.setattr(app_module, "classify_ticket", fake_classify)
    monkeypatch.setattr(app_module, "generate_resolution", fake_rag)

    client = flask_app.test_client()
    headers = _auth_header(flask_app, agent_id)
    resp = client.post(
        "/api/tickets",
        json={
            "description": "Unauthorized debit card transaction",
            "amount": 5000,
            "currency": "INR",
            "affected_users": 1,
            "service_down": False,
        },
        headers=headers,
    )
    assert resp.status_code == 201
    ticket = resp.get_json()["ticket"]
    assert ticket["ticket_id"] == "990e8400-e29b-41d4-a716-446655440099"
    assert ticket["category"] == "card_fraud"
    assert ticket["priority"] == "P2"
    assert ticket["status"] == "escalated"
    assert ticket["approval_status"] == "pending"
    assert ticket["resolved_at"] is None
    assert ticket["citations"] == ["KB001"]

    with flask_app.app_context():
        persisted = database.get_ticket(ticket["ticket_id"])
        assert persisted == ticket
        logs = database.get_audit_logs(ticket["ticket_id"])
        assert len(logs) == 1
        assert logs[0]["action"] == "ticket_created"


def test_abstention_clears_resolution_and_citations(flask_app, monkeypatch):
    with flask_app.app_context():
        agent_id = database.create_user("Agent", "abstain@example.com", "hash1", "agent")

    monkeypatch.setattr(
        app_module,
        "sanitize_ticket",
        lambda data, uid: {
            "ticket_id": "880e8400-e29b-41d4-a716-446655440088",
            "user_id": uid,
            "description": data["description"],
            "amount": 100,
            "currency": "INR",
            "masked_card": None,
            "affected_users": 1,
            "service_down": False,
            "created_at": "2026-12-10T15:30:00Z",
        },
    )
    monkeypatch.setattr(
        app_module,
        "classify_ticket",
        lambda desc: {"category": "other", "confidence": 0.85},
    )
    monkeypatch.setattr(
        app_module,
        "generate_resolution",
        lambda t: {
            "resolution": "Unsupported draft that must be hidden",
            "relevance_score": 0.12,
            "citations": ["KB999"],
            "financial_action_required": False,
        },
    )

    with flask_app.app_context():
        ticket = app_module.process_ticket({"description": "Unknown issue"}, agent_id)
        assert ticket["abstain"] is True
        assert ticket["resolution"] == "INSUFFICIENT_KNOWLEDGE"
        assert ticket["citations"] == []
        assert ticket["status"] == "escalated"


def test_page_routes_and_make_admin_cli(flask_app):
    client = flask_app.test_client()
    for route in (
        "/",
        "/login",
        "/register",
        "/dashboard",
        "/submit",
        "/tickets/sample-id-123",
        "/escalations",
    ):
        resp = client.get(route)
        assert resp.status_code == 200

    with flask_app.app_context():
        user_id = database.create_user("CLI User", "cli@example.com", "hash", "agent")
        assert database.get_user_by_id(user_id)["role"] == "agent"

    runner = flask_app.test_cli_runner()
    res = runner.invoke(args=["make-admin", "cli@example.com"])
    assert res.exit_code == 0
    assert "promoted to admin" in res.output

    with flask_app.app_context():
        assert database.get_user_by_email("cli@example.com")["role"] == "admin"

    missing = runner.invoke(args=["make-admin", "nobody@example.com"])
    assert missing.exit_code != 0


def test_api_error_handlers_return_structured_json(flask_app):
    client = flask_app.test_client()

    not_found = client.post("/api/nonexistent", json={})
    assert not_found.status_code == 404
    nf_json = not_found.get_json()
    assert nf_json["success"] is False
    assert nf_json["error"] == "Not Found"
    assert "/api/nonexistent" in nf_json["message"]

    method_not_allowed = client.delete("/api/tickets")
    assert method_not_allowed.status_code == 405
    mna_json = method_not_allowed.get_json()
    assert mna_json["success"] is False
    assert mna_json["error"] == "Method Not Allowed"
    assert "DELETE" in mna_json["message"]


