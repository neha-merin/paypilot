# PayPilot

PayPilot is an AI Payment Dispute and Compliance Resolution System (Milestone 3, building on SupportPilot). It sanitizes payment tickets, classifies them with machine learning, assigns a priority and SLA, retrieves knowledge, drafts cited resolutions, escalates sensitive cases for human approval and shows operational metrics.

Status: specification stage. No module is implemented yet.

- `SPECIFICATION.md` is the single source of truth for interfaces and file names.
- `DECISIONS.md` records the finalized team decisions (summarized in Section 23 of the specification).

## Tech stack

Python 3.11, Flask, Flask-JWT-Extended, SQLite, scikit-learn (TF-IDF and Logistic Regression), pandas, numpy, python-dotenv, pytest, and the Google Gemini API (free tier, model `gemini-3.8-flash`) through `google-genai`. Exact versions are pinned in `requirements.txt`.

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`:

| Variable | Purpose |
| --- | --- |
| `JWT_SECRET_KEY` | Strong random secret for signing tokens. Never commit it. |
| `DATABASE_PATH` | SQLite file, default `paypilot.db`. |
| `MIN_RELEVANCE` | Minimum RAG relevance, `0.25`. |
| `MIN_CONFIDENCE` | Minimum classification confidence, `0.60`. Lower values escalate. |
| `LLM_API_KEY` | Google Gemini API key (free tier). Not needed for tests. |
| `LLM_MODEL` | `gemini-3.8-flash`. |

## Admin setup

New users are agents. Promote an existing user to admin with:

```bash
flask --app app make-admin <email>
```

## Pages

`/` and `/login`, `/register`, `/dashboard` (admin), `/submit`, `/tickets/<ticket_id>`, `/escalations`. Agents land on `/submit` after login and admins on `/dashboard`.

## Tests

```bash
pytest
```

Tests use synthetic data and temporary databases, and the LLM is mocked.

## Team branches

| Member | Module | Branch command |
| --- | --- | --- |
| 1 | Data preparation and ML training | `git checkout -b ml-classification` |
| 2 | JWT authentication and secure intake | `git checkout -b auth-intake` |
| 3 | Priority triage, guardrails and escalation | `git checkout -b triage-guardrails` |
| 4 | RAG retrieval and resolution generation | `git checkout -b rag-resolution` |
| 5 | Database, dashboard, frontend and integration | `git checkout -b database-dashboard` |

Work only on your own branch, open a pull request after your tests pass, and do not merge your own pull request without team approval.
