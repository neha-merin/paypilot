# PayPilot Step 5: Finalized Decisions

## Instructions for the AI agent
- Apply these decisions to SPECIFICATION.md, requirements.txt, .env.example and README.md only.
- Do not implement any module.
- Replace conflicting or "proposed" wording in SPECIFICATION.md. Where a section is named below, edit that section.

## 1. Dataset and labels (Section 8)
- Synthetic data only. No real customer or payment data.
- About 100 unique rows per category (about 800 total), with varied wording.
- Keep the 8 categories in Section 7 unchanged.
- Stratified 80/20 train/test split, random_state=42.
- Commit dataset.csv, model.pkl and vectorizer.pkl.

## 2. Versions (Sections 3 and 18, requirements.txt)
Python 3.11. Pin exactly:
Flask==3.1.3
Flask-JWT-Extended==4.7.4
Werkzeug==3.1.9
pandas==3.1.2
numpy==2.4.6
scikit-learn==1.9.1
python-dotenv==1.2.4
pytest==9.2.0
google-genai==3.9.0

## 3. User database interface (Sections 9 and 12)
- create_user raises ValueError for a duplicate email. The register endpoint returns 409.
- Emails are trimmed and lowercased before saving or lookup.
- get_user_by_email and get_user_by_id return user_id, name, email, password_hash, role, created_at.
- Add set_user_role(email, role) -> bool to database.py.
- Admin setup: a CLI command in app.py, "flask --app app make-admin <email>".
- Passwords: minimum 8 characters. JWT access token expires after 60 minutes.

## 4. Priority and SLA (Section 10)
Apply the first rule that matches:
- P1: service_down is true, OR affected_users >= 100.
- P2: category is card_fraud or chargeback, OR affected_users >= 10, OR (currency is INR AND amount >= 50000).
- P3: category is ach_return, billing_error, settlement_issue, gateway_failure or payout_issue.
- P4: everything else.
SLA: P1 = 1h, P2 = 4h, P3 = 12h, P4 = 24h, counted in calendar hours from created_at.
These are internal demo targets. No regulatory or statutory deadline rules in this version.

## 5. Thresholds and guardrails (Sections 10, 11 and 17)
- MIN_RELEVANCE=0.25. MIN_CONFIDENCE=0.60.
- confidence below 0.60 causes escalation.
- financial_action_required is true if the generator says so OR the description or resolution mentions: refund, reversal, reverse, provisional credit, balance adjustment, credit the customer. guardrails.py runs this keyword check itself.
- Any financial action needs admin approval.

## 6. Knowledge base and LLM (Sections 11 and 17)
- Knowledge base: team-written demo SOPs, at least 2 per category (16 or more), reviewed by the team or mentor. Titles start with "Demo SOP". source_url is null. No invented laws or deadlines.
- Write SOPs using the same everyday words as the tickets, so TF-IDF can reach 0.25.
- LLM: Google Gemini API free tier, model gemini-3.8-flash, using the google-genai package.
- .env.example: LLM_API_KEY= , LLM_MODEL=gemini-3.8-flash , MIN_CONFIDENCE=0.60
- Tests mock the LLM, so they run without a key.

## 7. API and frontend (Sections 12 and 14)
- Keep the endpoints in Section 14. Add no new API endpoints.
- Page routes: / and /login, /register, /dashboard, /submit, /tickets/<ticket_id>, /escalations.
- Frontend sends "Authorization: Bearer <token>" and stores the token in sessionStorage.
- Agents see and open only their own tickets. Admins see all.
- Status changes, approve, reject and the dashboard are admin only.
- Escalations page uses GET /api/tickets?status=escalated.
- Agents landing after login go to /submit. Admins go to /dashboard.

## 8. Fix the branch commands (Part 4, Step 2, if present in the repo)
Member 1: git checkout -b ml-classification
Member 2: git checkout -b auth-intake
Member 3: git checkout -b triage-guardrails
Member 4: git checkout -b rag-resolution
Member 5: git checkout -b database-dashboard

## 9. Section 23
Rename to "Finalized Team Decisions" and summarize the decisions above.
