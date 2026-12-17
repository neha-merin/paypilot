"""End-to-end integration tests for PayPilot (Member 5).

These tests run the REAL auth, intake, triage, RAG retrieval, guardrails,
database and dashboard modules through the Flask application. Only two things
are replaced:

* the Gemini call (``generator._call_llm``) - tests must run without an API key
  or network access;
* in some tests, ``app.classify_ticket`` - so that confidence-dependent paths
  (confident vs. low-confidence tickets) are deterministic.

Every test uses its own temporary SQLite database.
"""

import json
import re

import pytest

import app as app_module
import database
import generator
from app import create_app

# Descriptions written with the Section 7 shared vocabulary so that the real
# TF-IDF retriever reaches the 0.25 relevance threshold.
BILLING_TEXT = "Customer charged twice for the same order, duplicate charge on the invoice, wrong amount."
FRAUD_TEXT = "Unauthorized transaction on a stolen card, fraudulent charge, customer did not make this purchase."
GATEWAY_TEXT = "Payment gateway down, checkout error, unable to process payments."
NO_MATCH_TEXT = "zzqx plumbing llama xylophone"


# --------------------------------------------------------------------------- #
# Fixtures and helpers
# --------------------------------------------------------------------------- #
@pytest.fixture
def prompts():
    """Collects every prompt that would have been sent to the LLM."""
    return []


@pytest.fixture
def fake_llm(monkeypatch, prompts):
    """Replace the Gemini call with a deterministic, grounded reply."""
    state = {"financial": False, "fail": False}

    def _fake(prompt: str) -> str:
        prompts.append(prompt)
        if state["fail"]:
            raise RuntimeError("simulated LLM outage")
        source_id = re.findall(r'<sop id="(KB\d+)">', prompt)[0]
        if state["financial"]:
            text = f"Investigate and recommend a provisional credit for admin approval. [{source_id}]"
        else:
            text = f"Follow the demo SOP steps and update the customer. [{source_id}]"
        return json.dumps(
            {
                "resolution": text,
                "citations": [source_id],
                "financial_action_required": state["financial"],
            }
        )

    monkeypatch.setattr(generator, "_call_llm", _fake)
    return state


@pytest.fixture
def confident(monkeypatch):
    """Make the classifier return a confident category chosen by the test."""
    chosen = {"category": "billing_error", "confidence": 0.93}
    monkeypatch.setattr(app_module, "classify_ticket", lambda description: dict(chosen))
    return chosen


@pytest.fixture
def client(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "integration.db"),
            "JWT_SECRET_KEY": "integration-test-secret-key-0123456789abcdef",
        }
    )
    with application.test_client() as test_client:
        test_client.application_ref = application
        yield test_client


def register_and_login(client, email, password="password123", name="Test User", admin=False):
    resp = client.post("/api/register", json={"name": name, "email": email, "password": password})
    assert resp.status_code == 201, resp.get_json()
    if admin:
        with client.application_ref.app_context():
            assert database.set_user_role(email, "admin") is True
    resp = client.post("/api/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body


def submit(client, headers, description, **extra):
    payload = {"description": description, "amount": 1200, "currency": "INR", "affected_users": 1}
    payload.update(extra)
    return client.post("/api/tickets", json=payload, headers=headers)


# --------------------------------------------------------------------------- #
# 1. Authentication and role routing
# --------------------------------------------------------------------------- #
def test_register_login_profile_flow(client):
    headers, login_body = register_and_login(client, "agent@example.com", name="Asha Agent")
    assert login_body["token_type"] == "Bearer"
    assert login_body["role"] == "agent"

    profile = client.get("/api/profile", headers=headers).get_json()
    assert profile["email"] == "agent@example.com"
    assert profile["role"] == "agent"
    assert "password_hash" not in profile
    assert "password_hash" not in json.dumps(profile)


def test_duplicate_registration_returns_409_and_short_password_400(client):
    register_and_login(client, "dup@example.com")
    dup = client.post("/api/register", json={"name": "X", "email": " DUP@example.com ", "password": "password123"})
    assert dup.status_code == 409
    short = client.post("/api/register", json={"name": "X", "email": "s@example.com", "password": "short"})
    assert short.status_code == 400


def test_wrong_password_is_rejected(client):
    register_and_login(client, "agent@example.com")
    resp = client.post("/api/login", json={"email": "agent@example.com", "password": "wrong-password"})
    assert resp.status_code == 401


def test_new_users_are_agents_and_cannot_self_promote(client):
    resp = client.post(
        "/api/register",
        json={"name": "Sneaky", "email": "sneaky@example.com", "password": "password123", "role": "admin"},
    )
    assert resp.status_code == 201
    login = client.post("/api/login", json={"email": "sneaky@example.com", "password": "password123"})
    assert login.get_json()["role"] == "agent"


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/profile"),
        ("get", "/api/tickets"),
        ("post", "/api/tickets"),
        ("get", "/api/tickets/some-id"),
        ("patch", "/api/tickets/some-id/status"),
        ("post", "/api/tickets/some-id/approve"),
        ("post", "/api/tickets/some-id/reject"),
        ("get", "/api/dashboard"),
    ],
)
def test_protected_endpoints_require_a_token(client, method, path):
    resp = getattr(client, method)(path)
    assert resp.status_code == 401
    assert resp.get_json()["success"] is False


def test_invalid_token_is_rejected(client):
    resp = client.get("/api/tickets", headers={"Authorization": "Bearer not.a.real.token"})
    assert resp.status_code == 401


def test_agent_cannot_use_admin_endpoints(client, fake_llm, confident):
    headers, _ = register_and_login(client, "agent@example.com")
    ticket_id = submit(client, headers, BILLING_TEXT).get_json()["ticket"]["ticket_id"]
    assert client.get("/api/dashboard", headers=headers).status_code == 403
    assert client.patch(f"/api/tickets/{ticket_id}/status", json={"status": "resolved"}, headers=headers).status_code == 403
    assert client.post(f"/api/tickets/{ticket_id}/approve", headers=headers).status_code == 403
    assert client.post(f"/api/tickets/{ticket_id}/reject", headers=headers).status_code == 403


# --------------------------------------------------------------------------- #
# 2. The full ticket pipeline
# --------------------------------------------------------------------------- #
def test_confident_ticket_flows_through_every_module(client, fake_llm, confident):
    headers, _ = register_and_login(client, "agent@example.com")
    resp = submit(client, headers, BILLING_TEXT)
    assert resp.status_code == 201
    ticket = resp.get_json()["ticket"]

    # intake (Member 2)
    assert re.fullmatch(r"[0-9a-f-]{36}", ticket["ticket_id"])
    assert ticket["created_at"].endswith("Z")
    # classification (mocked confidence) + triage (Member 3)
    assert ticket["category"] == "billing_error"
    assert ticket["priority"] == "P3" and ticket["sla_hours"] == 12
    # RAG (Member 4)
    assert ticket["citations"] and ticket["citations"][0].startswith("KB")
    assert ticket["relevance_score"] >= 0.25
    assert ticket["resolution"] != "INSUFFICIENT_KNOWLEDGE"
    # guardrails (Member 3): nothing to escalate
    assert ticket["status"] == "pending"
    assert ticket["escalation_required"] is False
    assert ticket["escalation_reason"] is None
    assert ticket["approval_status"] == "not_required"
    assert ticket["abstain"] is False
    # a draft never resolves a ticket
    assert ticket["resolved_at"] is None

    # persisted exactly as returned (Member 5)
    stored = client.get(f"/api/tickets/{ticket['ticket_id']}", headers=headers).get_json()["ticket"]
    assert stored == ticket

    # audit record written
    with client.application_ref.app_context():
        actions = [row["action"] for row in database.get_audit_logs(ticket["ticket_id"])]
    assert actions == ["ticket_created"]


def test_complete_ticket_has_every_spec_field(client, fake_llm, confident):
    headers, _ = register_and_login(client, "agent@example.com")
    ticket = submit(client, headers, BILLING_TEXT).get_json()["ticket"]
    expected = {
        "ticket_id", "user_id", "description", "amount", "currency", "masked_card", "affected_users",
        "service_down", "created_at", "category", "confidence", "priority", "sla_hours", "sla_deadline",
        "priority_reason", "resolution", "relevance_score", "citations", "financial_action_required",
        "escalation_required", "escalation_reason", "human_approval_required", "approval_status",
        "abstain", "status", "resolved_at",
    }
    assert set(ticket) == expected


def test_low_confidence_ticket_is_escalated(client, fake_llm, confident):
    confident["confidence"] = 0.30
    headers, _ = register_and_login(client, "agent@example.com")
    ticket = submit(client, headers, BILLING_TEXT).get_json()["ticket"]
    assert ticket["status"] == "escalated"
    assert ticket["escalation_required"] is True
    assert "confidence" in ticket["escalation_reason"].lower()
    assert ticket["human_approval_required"] is False


def test_p1_service_down_is_always_escalated(client, fake_llm, confident):
    confident.update(category="gateway_failure", confidence=0.95)
    headers, _ = register_and_login(client, "agent@example.com")
    ticket = submit(client, headers, GATEWAY_TEXT, service_down=True, affected_users=500).get_json()["ticket"]
    assert ticket["priority"] == "P1" and ticket["sla_hours"] == 1
    assert ticket["status"] == "escalated"
    assert "P1" in ticket["escalation_reason"]


def test_insufficient_knowledge_abstains_without_calling_the_llm(client, fake_llm, confident, prompts):
    headers, _ = register_and_login(client, "agent@example.com")
    ticket = submit(client, headers, NO_MATCH_TEXT).get_json()["ticket"]
    assert ticket["abstain"] is True
    assert ticket["resolution"] == "INSUFFICIENT_KNOWLEDGE"
    assert ticket["citations"] == []
    assert ticket["status"] == "escalated"
    assert prompts == [], "the LLM must not be called when relevance is too low"


def test_llm_outage_fails_safe(client, fake_llm, confident):
    fake_llm["fail"] = True
    headers, _ = register_and_login(client, "agent@example.com")
    resp = submit(client, headers, BILLING_TEXT)
    assert resp.status_code == 201
    ticket = resp.get_json()["ticket"]
    assert ticket["abstain"] is True
    assert ticket["resolution"] == "INSUFFICIENT_KNOWLEDGE"
    assert ticket["status"] == "escalated"
    assert ticket["resolved_at"] is None


def test_module_crash_never_returns_a_successful_ticket_or_saves_one(client, fake_llm, confident, monkeypatch):
    def boom(ticket):
        raise RuntimeError("triage exploded: secret internals")

    monkeypatch.setattr(app_module, "assign_priority", boom)
    headers, _ = register_and_login(client, "agent@example.com")
    resp = submit(client, headers, BILLING_TEXT)
    assert resp.status_code == 500
    body = resp.get_json()
    assert body["success"] is False
    assert "secret internals" not in json.dumps(body)
    assert client.get("/api/tickets", headers=headers).get_json()["tickets"] == []


@pytest.mark.parametrize(
    "payload",
    [
        {"description": ""},
        {"description": "   "},
        {"amount": 5},
        {"description": BILLING_TEXT, "amount": -5},
        {"description": BILLING_TEXT, "currency": "RUPEES"},
        {"description": BILLING_TEXT, "affected_users": -1},
        {"description": BILLING_TEXT, "service_down": "yes"},
    ],
)
def test_invalid_ticket_input_returns_400(client, fake_llm, confident, payload):
    headers, _ = register_and_login(client, "agent@example.com")
    resp = client.post("/api/tickets", json=payload, headers=headers)
    assert resp.status_code == 400
    assert resp.get_json()["success"] is False


# --------------------------------------------------------------------------- #
# 3. Sensitive data never leaves intake
# --------------------------------------------------------------------------- #
def test_pan_and_cvv_are_removed_everywhere(client, fake_llm, confident, prompts):
    headers, _ = register_and_login(client, "agent@example.com")
    resp = submit(
        client,
        headers,
        f"{BILLING_TEXT} My card 4111 1111 1111 1111 cvv 123 was charged.",
        card_number="4111111111111111",
        cvv="123",
    )
    ticket = resp.get_json()["ticket"]
    assert ticket["masked_card"] == "************1111"
    dumped = json.dumps(ticket)
    assert "4111111111111111" not in dumped and "4111 1111 1111 1111" not in dumped
    assert "cvv" not in ticket
    assert all("4111" not in p for p in prompts), "raw PAN must never reach the LLM"

    with client.application_ref.app_context():
        raw_rows = database._get_connection().execute("SELECT * FROM tickets").fetchall()
    assert "4111111111111111" not in json.dumps([tuple(r) for r in raw_rows])


# --------------------------------------------------------------------------- #
# 4. Financial actions, approval and rejection
# --------------------------------------------------------------------------- #
def _financial_ticket(client, fake_llm, confident, headers):
    confident.update(category="card_fraud", confidence=0.95)
    fake_llm["financial"] = True
    ticket = submit(client, headers, FRAUD_TEXT).get_json()["ticket"]
    assert ticket["financial_action_required"] is True
    assert ticket["human_approval_required"] is True
    assert ticket["approval_status"] == "pending"
    assert ticket["status"] == "escalated"
    return ticket["ticket_id"]


def test_admin_approval_records_decision_and_audit_log(client, fake_llm, confident):
    agent_headers, _ = register_and_login(client, "agent@example.com")
    admin_headers, admin_body = register_and_login(client, "admin@example.com", admin=True, name="Boss")
    ticket_id = _financial_ticket(client, fake_llm, confident, agent_headers)

    resp = client.post(f"/api/tickets/{ticket_id}/approve", json={"reason": "Checked with the bank"}, headers=admin_headers)
    assert resp.status_code == 200
    ticket = resp.get_json()["ticket"]
    assert ticket["approval_status"] == "approved"
    assert ticket["status"] == "in_progress"
    assert ticket["resolved_at"] is None, "approval alone must never resolve a ticket"

    with client.application_ref.app_context():
        logs = database.get_audit_logs(ticket_id)
    assert [row["action"] for row in logs] == ["ticket_created", "ticket_approved"]
    assert logs[1]["user_id"] == admin_body["user_id"]
    assert logs[1]["details"] == "Checked with the bank"


def test_approving_twice_is_a_conflict(client, fake_llm, confident):
    agent_headers, _ = register_and_login(client, "agent@example.com")
    admin_headers, _ = register_and_login(client, "admin@example.com", admin=True)
    ticket_id = _financial_ticket(client, fake_llm, confident, agent_headers)
    assert client.post(f"/api/tickets/{ticket_id}/approve", headers=admin_headers).status_code == 200
    assert client.post(f"/api/tickets/{ticket_id}/approve", headers=admin_headers).status_code == 409
    assert client.post(f"/api/tickets/{ticket_id}/reject", headers=admin_headers).status_code == 409


def test_rejection_keeps_ticket_escalated_and_blocks_resolution(client, fake_llm, confident):
    agent_headers, _ = register_and_login(client, "agent@example.com")
    admin_headers, _ = register_and_login(client, "admin@example.com", admin=True)
    ticket_id = _financial_ticket(client, fake_llm, confident, agent_headers)

    resp = client.post(f"/api/tickets/{ticket_id}/reject", json={"reason": "Not justified"}, headers=admin_headers)
    ticket = resp.get_json()["ticket"]
    assert ticket["approval_status"] == "rejected"
    assert ticket["status"] == "escalated"

    blocked = client.patch(f"/api/tickets/{ticket_id}/status", json={"status": "resolved"}, headers=admin_headers)
    assert blocked.status_code == 409
    assert client.get(f"/api/tickets/{ticket_id}", headers=admin_headers).get_json()["ticket"]["resolved_at"] is None


def test_pending_approval_blocks_resolution_until_approved(client, fake_llm, confident):
    agent_headers, _ = register_and_login(client, "agent@example.com")
    admin_headers, _ = register_and_login(client, "admin@example.com", admin=True)
    ticket_id = _financial_ticket(client, fake_llm, confident, agent_headers)

    assert client.patch(f"/api/tickets/{ticket_id}/status", json={"status": "resolved"}, headers=admin_headers).status_code == 409
    assert client.post(f"/api/tickets/{ticket_id}/approve", headers=admin_headers).status_code == 200
    done = client.patch(f"/api/tickets/{ticket_id}/status", json={"status": "resolved"}, headers=admin_headers)
    assert done.status_code == 200
    ticket = done.get_json()["ticket"]
    assert ticket["status"] == "resolved"
    assert ticket["resolved_at"].endswith("Z")


def test_invalid_status_value_is_rejected(client, fake_llm, confident):
    agent_headers, _ = register_and_login(client, "agent@example.com")
    admin_headers, _ = register_and_login(client, "admin@example.com", admin=True)
    ticket_id = submit(client, agent_headers, BILLING_TEXT).get_json()["ticket"]["ticket_id"]
    assert client.patch(f"/api/tickets/{ticket_id}/status", json={"status": "done"}, headers=admin_headers).status_code == 400
    assert client.patch("/api/tickets/missing/status", json={"status": "resolved"}, headers=admin_headers).status_code == 404


# --------------------------------------------------------------------------- #
# 5. Ownership and visibility
# --------------------------------------------------------------------------- #
def test_agents_only_see_their_own_tickets_and_admins_see_all(client, fake_llm, confident):
    alice, _ = register_and_login(client, "alice@example.com", name="Alice")
    bob, _ = register_and_login(client, "bob@example.com", name="Bob")
    admin, _ = register_and_login(client, "admin@example.com", admin=True)

    alice_ticket = submit(client, alice, BILLING_TEXT).get_json()["ticket"]["ticket_id"]
    bob_ticket = submit(client, bob, BILLING_TEXT).get_json()["ticket"]["ticket_id"]

    alice_list = {t["ticket_id"] for t in client.get("/api/tickets", headers=alice).get_json()["tickets"]}
    assert alice_list == {alice_ticket}

    assert client.get(f"/api/tickets/{alice_ticket}", headers=alice).status_code == 200
    assert client.get(f"/api/tickets/{bob_ticket}", headers=alice).status_code == 403

    admin_list = {t["ticket_id"] for t in client.get("/api/tickets", headers=admin).get_json()["tickets"]}
    assert admin_list == {alice_ticket, bob_ticket}


def test_user_id_comes_from_the_token_not_the_request_body(client, fake_llm, confident):
    alice, alice_body = register_and_login(client, "alice@example.com")
    ticket = submit(client, alice, BILLING_TEXT, user_id=9999).get_json()["ticket"]
    assert ticket["user_id"] == alice_body["user_id"]


def test_escalations_page_query_returns_only_escalated(client, fake_llm, confident):
    agent, _ = register_and_login(client, "agent@example.com")
    admin, _ = register_and_login(client, "admin@example.com", admin=True)
    submit(client, agent, BILLING_TEXT)  # pending
    confident["confidence"] = 0.2
    submit(client, agent, BILLING_TEXT)  # escalated

    escalated = client.get("/api/tickets?status=escalated", headers=admin).get_json()["tickets"]
    assert len(escalated) == 1 and escalated[0]["status"] == "escalated"
    assert client.get("/api/tickets?status=bogus", headers=admin).status_code == 400


# --------------------------------------------------------------------------- #
# 6. Dashboard stays in sync with the database
# --------------------------------------------------------------------------- #
def test_dashboard_reflects_real_pipeline_results(client, fake_llm, confident):
    agent, _ = register_and_login(client, "agent@example.com")
    admin, _ = register_and_login(client, "admin@example.com", admin=True)

    empty = client.get("/api/dashboard", headers=admin).get_json()
    assert empty["total_tickets"] == 0 and empty["average_resolution_hours"] == 0.0

    pending_id = submit(client, agent, BILLING_TEXT).get_json()["ticket"]["ticket_id"]
    confident.update(category="gateway_failure", confidence=0.9)
    submit(client, agent, GATEWAY_TEXT, service_down=True)  # P1, escalated

    metrics = client.get("/api/dashboard", headers=admin).get_json()
    assert metrics["total_tickets"] == 2
    assert metrics["pending_tickets"] == 1
    assert metrics["escalated_tickets"] == 1
    assert metrics["priority_counts"] == {"P1": 1, "P2": 0, "P3": 1, "P4": 0}

    client.patch(f"/api/tickets/{pending_id}/status", json={"status": "resolved"}, headers=admin)
    metrics = client.get("/api/dashboard", headers=admin).get_json()
    assert metrics["resolved_tickets"] == 1
    assert metrics["pending_tickets"] == 0
    assert metrics["resolved_last_12h"] == 1 and metrics["resolved_last_24h"] == 1
    assert metrics["average_resolution_hours"] >= 0.0
    assert metrics["sla_breached_tickets"] == 0


# --------------------------------------------------------------------------- #
# 7. Real classifier wired in (no classifier mock)
# --------------------------------------------------------------------------- #
def test_real_classifier_output_is_valid_inside_the_pipeline(client, fake_llm):
    headers, _ = register_and_login(client, "agent@example.com")
    ticket = submit(client, headers, FRAUD_TEXT).get_json()["ticket"]
    assert ticket["category"] in {
        "card_fraud", "chargeback", "ach_return", "billing_error",
        "settlement_issue", "gateway_failure", "payout_issue", "other",
    }
    assert isinstance(ticket["confidence"], float) and 0.0 <= ticket["confidence"] <= 1.0
    assert ticket["priority"] in {"P1", "P2", "P3", "P4"}
    # whatever the confidence, an un-approved draft can never be "resolved"
    assert ticket["status"] in {"pending", "escalated"} and ticket["resolved_at"] is None


# --------------------------------------------------------------------------- #
# 8. Pages and admin CLI
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("path", ["/", "/login", "/register", "/dashboard", "/submit", "/escalations", "/tickets/abc-123"])
def test_every_page_route_renders(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert b"<html" in resp.data


def test_pages_contain_no_secrets(client):
    for path in ["/login", "/submit", "/dashboard"]:
        html = client.get(path).data.decode()
        assert "JWT_SECRET_KEY" not in html and "LLM_API_KEY" not in html
    script = client.get("/static/script.js").data.decode()
    assert "JWT_SECRET_KEY" not in script and "LLM_API_KEY" not in script


def test_make_admin_cli_promotes_existing_user(client):
    register_and_login(client, "future.admin@example.com")
    runner = client.application_ref.test_cli_runner()
    result = runner.invoke(args=["make-admin", "  FUTURE.Admin@example.com "])
    assert result.exit_code == 0, result.output
    login = client.post("/api/login", json={"email": "future.admin@example.com", "password": "password123"})
    assert login.get_json()["role"] == "admin"

    missing = runner.invoke(args=["make-admin", "nobody@example.com"])
    assert missing.exit_code == 1
