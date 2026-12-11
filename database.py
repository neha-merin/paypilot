"""SQLite database layer for PayPilot (Member 5).

Provides user persistence, complete ticket persistence, and audit logging
using parameterized SQL queries.
"""

from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3

from flask import current_app, has_app_context

BASE_DIR = Path(__file__).resolve().parent

ALLOWED_ROLES = {"agent", "admin"}
ALLOWED_STATUSES = {"pending", "in_progress", "escalated", "resolved"}
ALLOWED_APPROVAL_STATUSES = {"not_required", "pending", "approved", "rejected"}

_TICKET_BOOL_FIELDS = (
    "service_down",
    "financial_action_required",
    "escalation_required",
    "human_approval_required",
    "abstain",
)


def _utc_now_iso() -> str:
    """Return the current UTC timestamp formatted as YYYY-MM-DDTHH:MM:SSZ."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_db_path(db_path: str | Path | None = None) -> str:
    """Resolve the SQLite database path from argument, Flask config, or env."""
    raw_path = db_path
    if raw_path is None and has_app_context():
        raw_path = current_app.config.get("DATABASE_PATH")
    if raw_path is None:
        raw_path = os.getenv("DATABASE_PATH", "paypilot.db")

    path_str = str(raw_path).strip()
    if not path_str:
        path_str = "paypilot.db"
    if path_str == ":memory:":
        return path_str

    candidate = Path(path_str)
    if not candidate.is_absolute():
        candidate = BASE_DIR / candidate
    candidate.parent.mkdir(parents=True, exist_ok=True)
    return str(candidate)


def _get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection configured with row factory."""
    resolved = _resolve_db_path(db_path)
    conn = sqlite3.connect(resolved)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | Path | None = None) -> None:
    """Create the users, tickets, and audit_logs tables if they do not exist."""
    with closing(_get_connection(db_path)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'agent',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    ticket_id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    description TEXT NOT NULL,
                    amount REAL NOT NULL DEFAULT 0,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    masked_card TEXT,
                    affected_users INTEGER NOT NULL DEFAULT 1,
                    service_down INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    category TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    priority TEXT NOT NULL,
                    sla_hours INTEGER NOT NULL,
                    sla_deadline TEXT NOT NULL,
                    priority_reason TEXT NOT NULL,
                    resolution TEXT NOT NULL,
                    relevance_score REAL NOT NULL,
                    citations TEXT NOT NULL,
                    financial_action_required INTEGER NOT NULL DEFAULT 0,
                    escalation_required INTEGER NOT NULL DEFAULT 0,
                    escalation_reason TEXT,
                    human_approval_required INTEGER NOT NULL DEFAULT 0,
                    approval_status TEXT NOT NULL,
                    abstain INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    resolved_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT,
                    user_id INTEGER,
                    action TEXT NOT NULL,
                    details TEXT,
                    timestamp TEXT NOT NULL
                )
                """
            )


def _normalize_email(email: str) -> str:
    """Trim and lowercase an email address, raising ValueError if empty."""
    if not isinstance(email, str) or not email.strip():
        raise ValueError("email must be a non-empty string")
    return email.strip().lower()


def _row_to_user(row: sqlite3.Row | None) -> dict | None:
    """Convert a SQLite user row to a plain dictionary."""
    if row is None:
        return None
    return {
        "user_id": int(row["user_id"]),
        "name": str(row["name"]),
        "email": str(row["email"]),
        "password_hash": str(row["password_hash"]),
        "role": str(row["role"]),
        "created_at": str(row["created_at"]),
    }


def _row_to_ticket(row: sqlite3.Row | None) -> dict | None:
    """Convert a SQLite ticket row to the standard ticket dictionary."""
    if row is None:
        return None

    raw_citations = row["citations"]
    if isinstance(raw_citations, str):
        try:
            parsed_citations = json.loads(raw_citations)
        except json.JSONDecodeError:
            parsed_citations = []
    elif isinstance(raw_citations, list):
        parsed_citations = raw_citations
    else:
        parsed_citations = []

    citations = [str(item) for item in parsed_citations]

    raw_amount = row["amount"]
    amount = int(raw_amount) if float(raw_amount).is_integer() else float(raw_amount)

    return {
        "ticket_id": str(row["ticket_id"]),
        "user_id": int(row["user_id"]),
        "description": str(row["description"]),
        "amount": amount,
        "currency": str(row["currency"]),
        "masked_card": row["masked_card"],
        "affected_users": int(row["affected_users"]),
        "service_down": bool(row["service_down"]),
        "created_at": str(row["created_at"]),
        "category": str(row["category"]),
        "confidence": float(row["confidence"]),
        "priority": str(row["priority"]),
        "sla_hours": int(row["sla_hours"]),
        "sla_deadline": str(row["sla_deadline"]),
        "priority_reason": str(row["priority_reason"]),
        "resolution": str(row["resolution"]),
        "relevance_score": float(row["relevance_score"]),
        "citations": citations,
        "financial_action_required": bool(row["financial_action_required"]),
        "escalation_required": bool(row["escalation_required"]),
        "escalation_reason": row["escalation_reason"],
        "human_approval_required": bool(row["human_approval_required"]),
        "approval_status": str(row["approval_status"]),
        "abstain": bool(row["abstain"]),
        "status": str(row["status"]),
        "resolved_at": row["resolved_at"],
    }


def create_user(name: str, email: str, password_hash: str, role: str = "agent") -> int:
    """Create a new user and return their integer user_id."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("name must be a non-empty string")
    normalized_email = _normalize_email(email)
    if not isinstance(password_hash, str) or not password_hash.strip():
        raise ValueError("password_hash must be a non-empty string")
    if role not in ALLOWED_ROLES:
        raise ValueError(f"role must be one of {sorted(ALLOWED_ROLES)}")

    created_at = _utc_now_iso()
    with closing(_get_connection()) as conn:
        try:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (name.strip(), normalized_email, password_hash, role, created_at),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("A user with this email already exists") from exc
        return int(cursor.lastrowid)


def get_user_by_email(email: str) -> dict | None:
    """Fetch a user by email (trimmed and lowercased) or return None."""
    normalized_email = _normalize_email(email)
    with closing(_get_connection()) as conn:
        row = conn.execute(
            """
            SELECT user_id, name, email, password_hash, role, created_at
            FROM users
            WHERE email = ?
            """,
            (normalized_email,),
        ).fetchone()
    return _row_to_user(row)


def get_user_by_id(user_id: int) -> dict | None:
    """Fetch a user by integer user_id or return None."""
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        raise ValueError("user_id must be an integer")
    with closing(_get_connection()) as conn:
        row = conn.execute(
            """
            SELECT user_id, name, email, password_hash, role, created_at
            FROM users
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()
    return _row_to_user(row)


def set_user_role(email: str, role: str) -> bool:
    """Update a user's role by email and return True if a row was updated."""
    normalized_email = _normalize_email(email)
    if role not in ALLOWED_ROLES:
        raise ValueError(f"role must be one of {sorted(ALLOWED_ROLES)}")
    with closing(_get_connection()) as conn:
        with conn:
            cursor = conn.execute(
                "UPDATE users SET role = ? WHERE email = ?",
                (role, normalized_email),
            )
    return cursor.rowcount > 0


def save_ticket(ticket: dict) -> dict:
    """Persist a complete ticket dictionary to SQLite."""
    if not isinstance(ticket, dict):
        raise ValueError("ticket must be a dictionary")

    ticket_id = ticket.get("ticket_id")
    if not isinstance(ticket_id, str) or not ticket_id.strip():
        raise ValueError("ticket_id must be a non-empty string")

    required_text = (
        "description",
        "currency",
        "created_at",
        "category",
        "priority",
        "sla_deadline",
        "priority_reason",
        "resolution",
        "approval_status",
        "status",
    )
    for field in required_text:
        if not isinstance(ticket.get(field), str) or not ticket.get(field).strip():
            raise ValueError(f"{field} must be a non-empty string")

    citations = ticket.get("citations", [])
    if not isinstance(citations, list):
        raise ValueError("citations must be a list")

    params = (
        ticket_id,
        int(ticket["user_id"]),
        str(ticket["description"]),
        float(ticket.get("amount", 0)),
        str(ticket.get("currency", "INR")),
        ticket.get("masked_card"),
        int(ticket.get("affected_users", 1)),
        int(bool(ticket.get("service_down", False))),
        str(ticket["created_at"]),
        str(ticket["category"]),
        float(ticket["confidence"]),
        str(ticket["priority"]),
        int(ticket["sla_hours"]),
        str(ticket["sla_deadline"]),
        str(ticket["priority_reason"]),
        str(ticket["resolution"]),
        float(ticket["relevance_score"]),
        json.dumps([str(c) for c in citations]),
        int(bool(ticket.get("financial_action_required", False))),
        int(bool(ticket.get("escalation_required", False))),
        ticket.get("escalation_reason"),
        int(bool(ticket.get("human_approval_required", False))),
        str(ticket["approval_status"]),
        int(bool(ticket.get("abstain", False))),
        str(ticket["status"]),
        ticket.get("resolved_at"),
    )

    with closing(_get_connection()) as conn:
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO tickets (
                        ticket_id, user_id, description, amount, currency,
                        masked_card, affected_users, service_down, created_at,
                        category, confidence, priority, sla_hours, sla_deadline,
                        priority_reason, resolution, relevance_score, citations,
                        financial_action_required, escalation_required, escalation_reason,
                        human_approval_required, approval_status, abstain, status, resolved_at
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    params,
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("Ticket with this ticket_id already exists") from exc

    return {
        "success": True,
        "ticket_id": ticket_id,
        "message": "Ticket saved successfully",
    }


def get_ticket(ticket_id: str) -> dict | None:
    """Fetch a single ticket dictionary by ticket_id or return None."""
    if not isinstance(ticket_id, str) or not ticket_id.strip():
        raise ValueError("ticket_id must be a non-empty string")
    with closing(_get_connection()) as conn:
        row = conn.execute(
            "SELECT * FROM tickets WHERE ticket_id = ?",
            (ticket_id,),
        ).fetchone()
    return _row_to_ticket(row)


def get_all_tickets() -> list[dict]:
    """Return all tickets ordered from newest to oldest."""
    with closing(_get_connection()) as conn:
        rows = conn.execute(
            "SELECT * FROM tickets ORDER BY created_at DESC"
        ).fetchall()
    return [_row_to_ticket(row) for row in rows]


def update_ticket_status(ticket_id: str, status: str) -> bool:
    """Update a ticket's status and manage resolved_at timestamp."""
    if not isinstance(ticket_id, str) or not ticket_id.strip():
        raise ValueError("ticket_id must be a non-empty string")
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"status must be one of {sorted(ALLOWED_STATUSES)}")

    resolved_at = _utc_now_iso() if status == "resolved" else None
    with closing(_get_connection()) as conn:
        with conn:
            cursor = conn.execute(
                "UPDATE tickets SET status = ?, resolved_at = ? WHERE ticket_id = ?",
                (status, resolved_at, ticket_id),
            )
    return cursor.rowcount > 0


def update_ticket_approval(ticket_id: str, approval_status: str, status: str) -> bool:
    """Update a ticket's approval_status and status."""
    if not isinstance(ticket_id, str) or not ticket_id.strip():
        raise ValueError("ticket_id must be a non-empty string")
    if approval_status not in ALLOWED_APPROVAL_STATUSES:
        raise ValueError(
            f"approval_status must be one of {sorted(ALLOWED_APPROVAL_STATUSES)}"
        )
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"status must be one of {sorted(ALLOWED_STATUSES)}")

    resolved_at = _utc_now_iso() if status == "resolved" else None
    with closing(_get_connection()) as conn:
        with conn:
            cursor = conn.execute(
                """
                UPDATE tickets
                SET approval_status = ?, status = ?, resolved_at = ?
                WHERE ticket_id = ?
                """,
                (approval_status, status, resolved_at, ticket_id),
            )
    return cursor.rowcount > 0


def add_audit_log(
    ticket_id: str | None,
    user_id: int | None,
    action: str,
    details: str | None = None,
) -> int:
    """Record an audit log entry and return its integer log_id."""
    if not isinstance(action, str) or not action.strip():
        raise ValueError("action must be a non-empty string")

    timestamp = _utc_now_iso()
    details_str = None if details is None else str(details)
    with closing(_get_connection()) as conn:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO audit_logs (ticket_id, user_id, action, details, timestamp)
                VALUES (?, ?, ?, ?, ?)
                """,
                (ticket_id, user_id, action.strip(), details_str, timestamp),
            )
        return int(cursor.lastrowid)


def get_audit_logs(ticket_id: str | None = None) -> list[dict]:
    """Return audit logs, optionally filtered by ticket_id."""
    with closing(_get_connection()) as conn:
        if ticket_id is not None:
            rows = conn.execute(
                "SELECT * FROM audit_logs WHERE ticket_id = ? ORDER BY log_id ASC",
                (ticket_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM audit_logs ORDER BY log_id ASC"
            ).fetchall()
    return [
        {
            "log_id": int(row["log_id"]),
            "ticket_id": row["ticket_id"],
            "user_id": row["user_id"],
            "action": str(row["action"]),
            "details": row["details"],
            "timestamp": str(row["timestamp"]),
        }
        for row in rows
    ]
