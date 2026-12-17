"""Load demo accounts and sample tickets through the REAL pipeline (Member 5).

Usage:  python seed_demo.py

Creates (if missing) a demo agent and a demo admin, then submits a handful of
synthetic tickets through process_ticket(), so every module (intake,
classifier, triage, RAG, guardrails, database) runs exactly as in production.
Resolutions need LLM_API_KEY in .env; without it tickets abstain safely and are
escalated with INSUFFICIENT_KNOWLEDGE.

Local demo only. Do not use these passwords anywhere real.
"""

from werkzeug.security import generate_password_hash

from app import create_app, process_ticket
from database import create_user, get_user_by_email, set_user_role

DEMO_AGENT = ("Demo Agent", "agent@paypilot.demo", "agent12345")
DEMO_ADMIN = ("Demo Admin", "admin@paypilot.demo", "admin12345")

SAMPLE_TICKETS = [
    {"description": "Unauthorized transaction on a stolen card, customer did not make this purchase.", "amount": 8500},
    {"description": "Customer charged twice for the same order, duplicate charge on the invoice.", "amount": 1200},
    {"description": "Payment gateway down, checkout error, unable to process payments.", "service_down": True, "affected_users": 250},
    {"description": "ACH return received, returned payment with insufficient funds.", "amount": 15000},
    {"description": "Merchant settlement delayed, funds not settled for two days.", "amount": 120000},
    {"description": "Vendor payout failed, wrong bank details for the beneficiary.", "amount": 40000},
    {"description": "Cardholder started a chargeback dispute, evidence needed for the issuing bank.", "amount": 6400},
    {"description": "How do I update contact details and get an invoice copy?", "amount": 0},
]


def _ensure_user(name, email, password, role):
    user = get_user_by_email(email)
    if user is None:
        create_user(name, email, generate_password_hash(password), role)
    elif user["role"] != role:
        set_user_role(email, role)
    return get_user_by_email(email)


def main() -> None:
    app = create_app()
    with app.app_context():
        agent = _ensure_user(*DEMO_AGENT, "agent")
        _ensure_user(*DEMO_ADMIN, "admin")
        for payload in SAMPLE_TICKETS:
            ticket = process_ticket(dict(payload), agent["user_id"])
            print(f"{ticket['priority']}  {ticket['status']:<10} {ticket['category']:<17} {ticket['ticket_id']}")
    print("\nDemo logins:")
    print(f"  agent  {DEMO_AGENT[1]} / {DEMO_AGENT[2]}")
    print(f"  admin  {DEMO_ADMIN[1]} / {DEMO_ADMIN[2]}")


if __name__ == "__main__":
    main()
