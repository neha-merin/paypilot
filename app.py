"""Main Flask application, API routes, and pipeline integration for PayPilot (Member 5)."""

from datetime import timedelta
import os
from pathlib import Path
import secrets

import click
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask_jwt_extended import JWTManager, get_jwt_identity, jwt_required

from dashboard import get_dashboard_metrics
from database import (
    ALLOWED_STATUSES,
    add_audit_log,
    get_all_tickets,
    get_ticket,
    get_user_by_id,
    init_db,
    save_ticket,
    set_user_role,
    update_ticket_approval,
    update_ticket_status,
)

# Conditional imports so Member 5's module loads cleanly before Members 1-4 merge
# and seamlessly connects to real modules once present or mocked in tests.
try:
    from auth import (
        auth_bp,
        get_current_user as _auth_get_current_user,
        require_admin as _auth_require_admin,
    )
except ImportError:
    auth_bp = None
    _auth_get_current_user = None
    _auth_require_admin = None

try:
    from intake import sanitize_ticket
except ImportError:
    sanitize_ticket = None

try:
    from classifier import classify_ticket
except ImportError:
    classify_ticket = None

try:
    from triage import assign_priority
except ImportError:
    assign_priority = None

try:
    from rag import generate_resolution
except ImportError:
    generate_resolution = None

try:
    from guardrails import check_guardrails, validate_approval
except ImportError:
    check_guardrails = None
    validate_approval = None


BASE_DIR = Path(__file__).resolve().parent


def _error_response(status_code: int, error: str, message: str):
    """Return a standardized JSON error response without exposing internals."""
    return (
        jsonify({"success": False, "error": error, "message": message}),
        status_code,
    )


def _resolve_current_user() -> dict | None:
    """Return the authenticated user dict for the current JWT request."""
    if _auth_get_current_user is not None:
        user = _auth_get_current_user()
        if isinstance(user, dict):
            return user

    identity = get_jwt_identity()
    if identity is None:
        return None
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None
    return get_user_by_id(user_id)


def _resolve_admin_user() -> tuple[dict | None, tuple | None]:
    """Verify the current user is an admin, returning (user, error_response)."""
    if _auth_require_admin is not None:
        try:
            user = _auth_require_admin()
            if isinstance(user, dict) and user.get("role") == "admin":
                return user, None
            return None, _error_response(
                403, "Permission denied", "Administrator access required"
            )
        except PermissionError:
            return None, _error_response(
                403, "Permission denied", "Administrator access required"
            )

    user = _resolve_current_user()
    if user is None:
        return None, _error_response(
            401, "Unauthorized", "Authenticated user record not found"
        )
    if user.get("role") != "admin":
        return None, _error_response(
            403, "Permission denied", "Administrator access required"
        )
    return user, None


def process_ticket(data: dict, user_id: int) -> dict:
    """Execute the end-to-end ticket processing pipeline and persist the result."""
    if any(
        fn is None
        for fn in (
            sanitize_ticket,
            classify_ticket,
            assign_priority,
            generate_resolution,
            check_guardrails,
        )
    ):
        raise RuntimeError("One or more ticket processing modules are unavailable")

    ticket = sanitize_ticket(data, user_id)
    ticket.update(classify_ticket(ticket["description"]))
    ticket.update(assign_priority(ticket))
    ticket.update(generate_resolution(ticket))
    ticket.update(check_guardrails(ticket))

    if ticket.get("abstain"):
        ticket["resolution"] = "INSUFFICIENT_KNOWLEDGE"
        ticket["citations"] = []

    ticket["financial_action_required"] = bool(
        ticket.get("financial_action_required")
        or ticket.get("human_approval_required")
    )
    ticket["resolved_at"] = None

    save_ticket(ticket)
    return ticket


def _handle_approval(ticket_id: str, decision: str):
    """Shared handler for administrator ticket approval and rejection."""
    admin_user, err = _resolve_admin_user()
    if err is not None:
        return err

    ticket = get_ticket(ticket_id)
    if ticket is None:
        return _error_response(404, "Not found", "Ticket not found")

    if validate_approval is None:
        return _error_response(
            500, "Internal processing error", "Guardrail validation unavailable"
        )

    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return _error_response(400, "Invalid input", "Request body must be JSON")
    reason = body.get("reason")
    if reason is not None and not isinstance(reason, str):
        return _error_response(400, "Invalid input", "Reason must be a string")

    try:
        result = validate_approval(ticket, decision, admin_user["role"])
    except ValueError as exc:
        return _error_response(409, "Conflicting operation", str(exc))

    updated = update_ticket_approval(
        ticket_id, result["approval_status"], result["status"]
    )
    if not updated:
        return _error_response(404, "Not found", "Ticket not found")

    default_note = (
        "Approved by administrator"
        if decision == "approved"
        else "Rejected by administrator"
    )
    audit_details = reason.strip() if isinstance(reason, str) and reason.strip() else default_note
    add_audit_log(
        ticket_id,
        admin_user["user_id"],
        f"ticket_{decision}",
        audit_details,
    )

    updated_ticket = get_ticket(ticket_id)
    return jsonify({"success": True, "ticket": updated_ticket}), 200


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the PayPilot Flask application."""
    load_dotenv(BASE_DIR / ".env")

    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )

    jwt_secret = os.getenv("JWT_SECRET_KEY") or secrets.token_hex(32)
    app.config.from_mapping(
        SECRET_KEY=jwt_secret,
        JWT_SECRET_KEY=jwt_secret,
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=60),
        DATABASE_PATH=os.getenv("DATABASE_PATH", "paypilot.db"),
    )

    if test_config is not None:
        app.config.update(test_config)

    jwt = JWTManager(app)

    @jwt.unauthorized_loader
    def _jwt_missing(reason: str):
        return _error_response(401, "Unauthorized", "Authentication token is required")

    @jwt.invalid_token_loader
    def _jwt_invalid(reason: str):
        return _error_response(401, "Unauthorized", "Invalid authentication token")

    @jwt.expired_token_loader
    def _jwt_expired(jwt_header: dict, jwt_payload: dict):
        return _error_response(401, "Unauthorized", "Authentication token has expired")

    @jwt.revoked_token_loader
    def _jwt_revoked(jwt_header: dict, jwt_payload: dict):
        return _error_response(401, "Unauthorized", "Authentication token was revoked")

    if auth_bp is not None:
        app.register_blueprint(auth_bp)

    @app.errorhandler(401)
    def _handle_unauthorized(err):
        if request.path.startswith("/api/"):
            desc = getattr(err, "description", None) or "Authentication is required"
            return _error_response(401, "Unauthorized", str(desc))
        return err

    @app.errorhandler(403)
    def _handle_forbidden(err):
        if request.path.startswith("/api/"):
            desc = getattr(err, "description", None) or "Administrator access required"
            return _error_response(403, "Permission denied", str(desc))
        return err

    @app.errorhandler(404)
    def _handle_not_found(err):
        if request.path.startswith("/api/"):
            if request.path in {"/api/login", "/api/register", "/api/profile"} and auth_bp is None:
                return _error_response(
                    404,
                    "Not Found",
                    f"Endpoint {request.path} is unavailable because auth.py (Member 2) is not loaded yet.",
                )
            return _error_response(
                404,
                "Not Found",
                f"The requested endpoint {request.path} was not found.",
            )
        return err

    @app.errorhandler(405)
    def _handle_method_not_allowed(err):
        if request.path.startswith("/api/"):
            return _error_response(
                405,
                "Method Not Allowed",
                f"HTTP method {request.method} is not allowed for {request.path}.",
            )
        return err

    @app.errorhandler(500)
    def _handle_server_error(err):
        if request.path.startswith("/api/"):
            return _error_response(
                500,
                "Internal Server Error",
                "An unexpected internal processing error occurred.",
            )
        return err

    with app.app_context():
        init_db(app.config["DATABASE_PATH"])

    # ---- Page routes ----

    @app.get("/")
    @app.get("/login")
    def login_page():
        return render_template("login.html")

    @app.get("/register")
    def register_page():
        return render_template("register.html")

    @app.get("/dashboard")
    def dashboard_page():
        return render_template("dashboard.html")

    @app.get("/submit")
    def submit_page():
        return render_template("submit_ticket.html")

    @app.get("/tickets/<ticket_id>")
    def ticket_details_page(ticket_id: str):
        return render_template("ticket_details.html", ticket_id=ticket_id)

    @app.get("/escalations")
    def escalations_page():
        return render_template("escalations.html")

    # ---- Ticket & Dashboard API routes ----

    @app.post("/api/tickets")
    @jwt_required()
    def create_ticket_endpoint():
        current_user = _resolve_current_user()
        if current_user is None:
            return _error_response(
                401, "Unauthorized", "Authenticated user record not found"
            )

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _error_response(
                400, "Invalid input", "Request body must be a JSON object"
            )

        description = data.get("description")
        if not isinstance(description, str) or not description.strip():
            return _error_response(
                400, "Invalid input", "Ticket description is required"
            )

        try:
            ticket = process_ticket(data, int(current_user["user_id"]))
        except ValueError as exc:
            return _error_response(400, "Invalid input", str(exc))
        except Exception:
            return _error_response(
                500, "Internal processing error", "Unable to process ticket"
            )

        add_audit_log(
            ticket["ticket_id"],
            int(current_user["user_id"]),
            "ticket_created",
            f"Priority {ticket['priority']}, status {ticket['status']}",
        )
        return jsonify({"success": True, "ticket": ticket}), 201

    @app.get("/api/tickets")
    @jwt_required()
    def list_tickets_endpoint():
        current_user = _resolve_current_user()
        if current_user is None:
            return _error_response(
                401, "Unauthorized", "Authenticated user record not found"
            )

        status_filter = request.args.get("status")
        if status_filter is not None and status_filter not in ALLOWED_STATUSES:
            return _error_response(
                400,
                "Invalid input",
                f"Status filter must be one of {sorted(ALLOWED_STATUSES)}",
            )

        tickets = get_all_tickets()
        if current_user.get("role") != "admin":
            tickets = [
                t for t in tickets if t.get("user_id") == current_user.get("user_id")
            ]

        if status_filter is not None:
            tickets = [t for t in tickets if t.get("status") == status_filter]

        return jsonify({"success": True, "tickets": tickets}), 200

    @app.get("/api/tickets/<ticket_id>")
    @jwt_required()
    def get_ticket_endpoint(ticket_id: str):
        current_user = _resolve_current_user()
        if current_user is None:
            return _error_response(
                401, "Unauthorized", "Authenticated user record not found"
            )

        ticket = get_ticket(ticket_id)
        if ticket is None:
            return _error_response(404, "Not found", "Ticket not found")

        if (
            current_user.get("role") != "admin"
            and ticket.get("user_id") != current_user.get("user_id")
        ):
            return _error_response(
                403, "Permission denied", "You may only access your own tickets"
            )

        return jsonify({"success": True, "ticket": ticket}), 200

    @app.patch("/api/tickets/<ticket_id>/status")
    @jwt_required()
    def update_ticket_status_endpoint(ticket_id: str):
        admin_user, err = _resolve_admin_user()
        if err is not None:
            return err

        ticket = get_ticket(ticket_id)
        if ticket is None:
            return _error_response(404, "Not found", "Ticket not found")

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return _error_response(
                400, "Invalid input", "Request body must be a JSON object"
            )

        new_status = body.get("status")
        if not isinstance(new_status, str) or new_status not in ALLOWED_STATUSES:
            return _error_response(
                400,
                "Invalid input",
                f"status must be one of {sorted(ALLOWED_STATUSES)}",
            )

        if (
            new_status == "resolved"
            and ticket.get("human_approval_required")
            and ticket.get("approval_status") in {"pending", "rejected"}
        ):
            return _error_response(
                409,
                "Conflicting operation",
                "Ticket requires administrator approval before it can be resolved",
            )

        updated = update_ticket_status(ticket_id, new_status)
        if not updated:
            return _error_response(404, "Not found", "Ticket not found")

        add_audit_log(
            ticket_id,
            admin_user["user_id"],
            "status_updated",
            f"Status changed from {ticket['status']} to {new_status}",
        )
        updated_ticket = get_ticket(ticket_id)
        return jsonify({"success": True, "ticket": updated_ticket}), 200

    @app.post("/api/tickets/<ticket_id>/approve")
    @jwt_required()
    def approve_ticket_endpoint(ticket_id: str):
        return _handle_approval(ticket_id, "approved")

    @app.post("/api/tickets/<ticket_id>/reject")
    @jwt_required()
    def reject_ticket_endpoint(ticket_id: str):
        return _handle_approval(ticket_id, "rejected")

    @app.get("/api/dashboard")
    @jwt_required()
    def dashboard_metrics_endpoint():
        _, err = _resolve_admin_user()
        if err is not None:
            return err

        metrics = get_dashboard_metrics()
        return jsonify(metrics), 200

    # ---- CLI commands ----

    @app.cli.command("make-admin")
    @click.argument("email")
    def make_admin_command(email: str) -> None:
        """Promote an existing user account to the admin role."""
        init_db(app.config["DATABASE_PATH"])
        try:
            updated = set_user_role(email, "admin")
        except ValueError as exc:
            click.echo(f"Error: {exc}", err=True)
            raise SystemExit(1)
        if not updated:
            click.echo(f"No user found with email: {email}", err=True)
            raise SystemExit(1)
        click.echo(f"User '{email.strip().lower()}' promoted to admin.")

    return app


if __name__ == "__main__":
    application = create_app()
    debug_enabled = os.getenv("FLASK_DEBUG", "false").strip().lower() == "true"
    application.run(host="127.0.0.1", port=5000, debug=debug_enabled)
