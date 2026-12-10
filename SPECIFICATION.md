# PayPilot – Common Project Implementation Specification

## 1. Project Background

PayPilot is an AI Payment Dispute and Compliance Resolution System developed as part of Milestone 3, building on the earlier SupportPilot milestones.

The system processes payment-related tickets, sanitizes sensitive information, classifies tickets using machine learning, assigns priorities, retrieves relevant knowledge, generates cited resolution drafts, escalates sensitive cases for human approval and monitors operational performance.

The project is being developed by a team of five members working independently and simultaneously using separate branches of the same GitHub repository.

Each member may use a different AI coding assistant. Therefore, all implementation must strictly follow this common specification to ensure compatibility during integration.

## 2. General Instructions for AI Coding Agents

- Read this entire specification before implementing anything.
- Implement only the module assigned to the current team member.
- Do not create a separate project or duplicate the PayPilot repository.
- Do not create a separate Flask application for each module.
- Do not modify files assigned to other members.
- Do not rename agreed files, functions or JSON keys.
- Do not introduce unnecessary frameworks or complicated architecture.
- Keep the implementation simple, modular and easy for a student to understand and explain.
- Use dummy inputs wherever another member's module is not yet available.
- Do not create permanent replacement implementations for other members' modules.
- Keep dummy data and mock functions inside test files.
- Inspect the existing repository before creating or modifying files.
- Preserve reusable code from earlier milestones where compatible.
- Ask for team approval before changing any common interface.
- Implement and run independent tests before declaring a module complete.
- Never commit API keys, passwords, JWT secrets or sensitive payment data.
- Work only on the assigned GitHub branch.
- Do not push directly to main or merge pull requests automatically.
- Do not claim that tests passed unless they were actually executed successfully.

## 3. Common Technology Stack

- Programming language: Python 3.11
- Backend: Flask
- Frontend: HTML, CSS and JavaScript
- Machine learning: Scikit-learn
- Data processing: Pandas and NumPy
- Feature extraction: TF-IDF
- Classification: Logistic Regression
- Authentication: Flask-JWT-Extended
- Password hashing: Werkzeug
- Database: SQLite
- Knowledge base: JSON
- Knowledge retrieval: TF-IDF and cosine similarity
- Resolution generation: Grounded RAG
- Model storage: Pickle
- Environment configuration: python-dotenv
- Testing: pytest
- Version control: Git and GitHub

Use the same dependency versions across all five modules.

The exact LLM provider for resolution generation must be agreed upon by the team. Do not independently introduce different LLM providers.

## 4. Team Responsibilities

Member 1: Data Preparation and ML Model Training

Branch: ml-classification

Member 2: JWT Authentication and Secure Data Intake

Branch: auth-intake

Member 3: Priority Triage, Guardrails and Human Escalation

Branch: triage-guardrails

Member 4: RAG Knowledge Retrieval and Resolution Generation

Branch: rag-resolution

Member 5: Database, Dashboard, Frontend and Final Integration

Branch: database-dashboard

## 5. Final Project Folder Structure

```text
PayPilot/
├── app.py
├── requirements.txt
├── README.md
├── SPECIFICATION.md
├── .gitignore
├── .env.example
├── .env
├── paypilot.db
│
├── data/
│   ├── dataset.csv
│   └── knowledge_base.json
│
├── models/
│   ├── model.pkl
│   └── vectorizer.pkl
│
├── train_model.py
├── classifier.py
├── auth.py
├── intake.py
├── triage.py
├── guardrails.py
├── rag.py
├── analyzer.py
├── retriever.py
├── generator.py
├── database.py
├── dashboard.py
│
├── templates/
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── submit_ticket.html
│   ├── ticket_details.html
│   └── escalations.html
│
├── static/
│   ├── style.css
│   └── script.js
│
└── tests/
    ├── test_classifier.py
    ├── test_auth.py
    ├── test_intake.py
    ├── test_triage.py
    ├── test_guardrails.py
    ├── test_rag.py
    ├── test_database.py
    ├── test_dashboard.py
    └── test_integration.py
```

The .env file and paypilot.db must be generated locally and must not be committed to GitHub.

## 6. Common Programming Rules

- Use snake_case for Python functions, variables and JSON keys.
- Use Python dictionaries for internal communication between modules.
- Use JSON for API requests and responses.
- Each module must return only the fields it is responsible for generating.
- Functions accepting ticket dictionaries must tolerate additional fields.
- Do not unexpectedly modify the input dictionary.
- Use native Python strings, integers, floats, lists and Booleans in returned dictionaries.
- Convert NumPy-specific values into native Python values before returning them.
- Use None in Python and null in JSON for permitted missing values.
- Use True and False in Python and true and false in JSON.
- Use UTC ISO 8601 timestamps in the format YYYY-MM-DDTHH:MM:SSZ.
- Use backend-generated UUID strings for unique ticket IDs.
- Resolve dataset and model paths relative to the project files using pathlib, not hardcoded laptop-specific paths.
- Do not train the ML model every time the application starts.
- Do not start a Flask server when a module is imported.
- Do not create database tables or make external API calls unnecessarily during module imports.
- Use ValueError for invalid module inputs.
- Unexpected processing errors must be handled by the main application.
- Errors must not expose secrets, sensitive input or internal stack traces to users.

## 7. Common Classification Categories

The following exact category names must be used by all members:

- card_fraud
- chargeback
- ach_return
- billing_error
- settlement_issue
- gateway_failure
- payout_issue
- other

Do not change capitalization or spelling.

## 8. Member 1 – Data Preparation and ML Classification

### Responsibilities

- Collect and prepare the payment ticket dataset.
- Clean, sanitize and label the dataset.
- Remove duplicate records.
- Split the dataset into training and testing sets.
- Implement TF-IDF feature extraction.
- Train a Logistic Regression classifier.
- Evaluate accuracy, precision, recall, F1-score and confusion matrix.
- Save the trained model and vectorizer.
- Implement real-time ticket classification.

Use random_state=42 for reproducibility.

Fit the TF-IDF vectorizer using training data only to prevent data leakage.

### Dataset Format

File: data/dataset.csv

```csv
description,category
"Unauthorized debit card transaction",card_fraud
"Customer requesting chargeback",chargeback
"ACH payment returned",ach_return
"Customer charged twice",billing_error
"Payment gateway unavailable",gateway_failure
```

### Required Public Function

File: classifier.py

```python
def classify_ticket(description: str) -> dict:
    ...
```

### Input

A sanitized description string:

```python
"Unauthorized debit card transaction"
```

### Output

```json
{
  "category": "card_fraud",
  "confidence": 0.92
}
```

The confidence value must be a native Python float between 0 and 1, obtained from the classifier's predicted class probability.

### Expected Files

```text
data/dataset.csv
models/model.pkl
models/vectorizer.pkl
train_model.py
classifier.py
tests/test_classifier.py
```

### Independent Testing

Test using sanitized sample ticket descriptions.

Do not import auth.py, intake.py, triage.py, rag.py or app.py.

## 9. Member 2 – JWT Authentication and Secure Data Intake

### Responsibilities

- User registration and login.
- Password hashing.
- JWT generation, expiration and validation.
- Role-based access control.
- Protected endpoints.
- Ticket validation.
- PAN masking and CVV removal.
- Sensitive information sanitization.
- Unique ticket ID generation.
- UTC timestamp generation.
- Standardized ticket dictionary creation.

### Authentication Architecture

Implement authentication as a Flask Blueprint named auth_bp in auth.py.

The main Flask application will register the Blueprint.

Do not create a separate production Flask application.

The main application will initialize JWTManager and configure the JWT secret.

Use string user IDs as JWT identities. Convert the verified identity into an integer when required by the database.

Newly registered users must receive the agent role.

Users must not be allowed to register themselves as administrators.

Administrative privileges must be assigned through a trusted administrative setup.

### Registration Endpoint

POST /api/register

Input:

```json
{
  "name": "Sample User",
  "email": "agent@example.com",
  "password": "example_password"
}
```

Output:

```json
{
  "success": true,
  "message": "User registered successfully",
  "user_id": 1
}
```

### Login Endpoint

POST /api/login

Input:

```json
{
  "email": "agent@example.com",
  "password": "example_password"
}
```

Output:

```json
{
  "access_token": "generated_jwt_token",
  "token_type": "Bearer",
  "user_id": 1,
  "role": "agent"
}
```

### Profile Endpoint

GET /api/profile

Output:

```json
{
  "user_id": 1,
  "name": "Sample User",
  "email": "agent@example.com",
  "role": "agent"
}
```

Protected requests must include:

```http
Authorization: Bearer <access_token>
```

### Required Public Functions

File: auth.py

```python
def get_current_user() -> dict:
    ...

def require_admin() -> dict:
    ...
```

These functions are called within authenticated Flask requests.

get_current_user returns the verified user's information.

require_admin returns the verified user if they have the admin role and rejects unauthorized access otherwise.

### Secure Intake Function

File: intake.py

```python
def sanitize_ticket(data: dict, user_id: int) -> dict:
    ...
```

Input:

```json
{
  "description": "Unauthorized debit card transaction",
  "amount": 5000,
  "currency": "INR",
  "card_number": "4111111111111111",
  "cvv": "123",
  "affected_users": 1,
  "service_down": false
}
```

Output:

```json
{
  "ticket_id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": 1,
  "description": "Unauthorized debit card transaction",
  "amount": 5000,
  "currency": "INR",
  "masked_card": "************1111",
  "affected_users": 1,
  "service_down": false,
  "created_at": "2026-12-10T15:30:00Z"
}
```

### Validation Rules

- description: Required non-empty string.
- amount: Non-negative number, default 0.
- currency: Three-letter uppercase currency code, default INR.
- affected_users: Non-negative integer, default 1.
- service_down: Boolean, default false.
- card_number: Optional.
- cvv: Must be discarded immediately if supplied.
- masked_card: null when no card number is provided.
- user_id: Obtained from verified authentication, not the request body.
- ticket_id: Generated by the backend.

The actual frontend must not request CVV or full card numbers. The raw card fields above are included only to test sanitization.

Remove sensitive card information from free-text descriptions as well.

Never log raw request bodies containing payment details.

### Database Dependency

Member 2 must use the database interface agreed with Member 5.

Do not implement a second production database.

During independent testing, mock the database functions or use a temporary test database.

### Expected Files

```text
auth.py
intake.py
tests/test_auth.py
tests/test_intake.py
```

## 10. Member 3 – Priority Triage and Guardrails

### Responsibilities

- Deterministic P1–P4 priority classification.
- Business impact assessment.
- Internal SLA calculation.
- Applicable regulatory deadline checking using verified rules.
- Human escalation.
- Relevance threshold validation.
- Abstention.
- Financial action restrictions.
- Approval and rejection validation.

### Priority Classification Function

File: triage.py

```python
def assign_priority(ticket: dict) -> dict:
    ...
```

Input:

```json
{
  "description": "Unauthorized debit card transaction",
  "category": "card_fraud",
  "confidence": 0.92,
  "amount": 5000,
  "currency": "INR",
  "affected_users": 1,
  "service_down": false,
  "created_at": "2026-12-10T15:30:00Z"
}
```

Output:

```json
{
  "priority": "P2",
  "sla_hours": 4,
  "sla_deadline": "2026-12-10T19:30:00Z",
  "priority_reason": "Reported unauthorized transaction"
}
```

### Proposed Internal Priority Rules

Apply the rules in priority order, starting with P1.

- P1: Major service outage or widespread payment disruption.
- P2: Individual card fraud or serious payment dispute.
- P3: Non-critical operational payment issue.
- P4: General payment enquiry or low-impact issue.

Proposed demonstration SLA targets:

- P1: 1 hour
- P2: 4 hours
- P3: 12 hours
- P4: 24 hours

These are internal demonstration targets, not statutory deadlines. Exact business-impact thresholds and applicable regulatory rules must be approved by the team before implementation.

### Guardrail Function

File: guardrails.py

```python
def check_guardrails(ticket: dict) -> dict:
    ...
```

Input:

```json
{
  "description": "Unauthorized debit card transaction",
  "category": "card_fraud",
  "priority": "P2",
  "confidence": 0.92,
  "resolution": "Forward to dispute investigation team. [KB001]",
  "relevance_score": 0.85,
  "citations": ["KB001"],
  "financial_action_required": true
}
```

Output:

```json
{
  "escalation_required": true,
  "escalation_reason": "Financial action requires human approval",
  "human_approval_required": true,
  "approval_status": "pending",
  "abstain": false,
  "status": "escalated"
}
```

### Mandatory Rules

- Minimum RAG relevance threshold: 0.25.
- Relevance below 0.25 must cause abstention and escalation.
- Missing citations must cause abstention and escalation.
- INSUFFICIENT_KNOWLEDGE must cause abstention and escalation.
- All P1 tickets must be escalated.
- Refunds, provisional credits and balance adjustments require authorized human approval.
- Financial action detection must not depend solely on an AI-generated Boolean.
- Uncertain cases must be referred for human review.
- A proposed classification confidence threshold of 0.60 may be used for the demonstration, subject to team approval and model evaluation.
- If multiple escalation reasons exist, combine them into one explanatory string.
- If no escalation is required, escalation_reason must be null.
- If abstain is true, the application must not expose an unsupported resolution draft as valid guidance.
- The system must never automatically execute a financial transaction.
- Generating a resolution draft must not mark the ticket as resolved.

### Normal Guardrail Output

```json
{
  "escalation_required": false,
  "escalation_reason": null,
  "human_approval_required": false,
  "approval_status": "not_required",
  "abstain": false,
  "status": "pending"
}
```

### Approval Validation Function

```python
def validate_approval(ticket: dict, decision: str, role: str) -> dict:
    ...
```

Allowed decisions:

- approved
- rejected

Only authorized administrators may record approval decisions.

Only tickets awaiting approval may be approved or rejected.

Output for a valid approval:

```json
{
  "approval_status": "approved",
  "status": "in_progress"
}
```

Output for a valid rejection:

```json
{
  "approval_status": "rejected",
  "status": "escalated"
}
```

Approval records a human decision only. It does not execute a refund, credit or balance adjustment.

### Expected Files

```text
triage.py
guardrails.py
tests/test_triage.py
tests/test_guardrails.py
```

### Independent Testing

Use dummy classification and RAG dictionaries.

Do not import the actual ML classifier or RAG pipeline.

## 11. Member 4 – RAG Knowledge Retrieval and Resolution Generation

### Responsibilities

- Prepare verified payment SOPs.
- Create a structured knowledge base.
- Implement query analysis.
- Implement TF-IDF knowledge retrieval.
- Calculate cosine similarity.
- Rank relevant documents.
- Generate grounded resolution drafts.
- Include citations.
- Handle insufficient knowledge.
- Identify proposed financial actions.

### Knowledge Base Format

File: data/knowledge_base.json

```json
[
  {
    "source_id": "KB001",
    "category": "card_fraud",
    "title": "Unauthorized Transaction SOP",
    "content": "Verified procedure for handling unauthorized transactions.",
    "source_url": null
  }
]
```

The above content is a placeholder. Actual knowledge base content must be verified and traceable.

Do not invent regulatory deadlines or financial policies.

### Internal Functions

File: analyzer.py

```python
def analyze_query(ticket: dict) -> str:
    ...
```

File: retriever.py

```python
def retrieve_documents(query: str, top_k: int = 3) -> list:
    ...
```

Each retrieved document must follow this format:

```json
{
  "source_id": "KB001",
  "category": "card_fraud",
  "title": "Unauthorized Transaction SOP",
  "content": "Verified SOP content.",
  "source_url": null,
  "relevance_score": 0.85
}
```

File: generator.py

```python
def generate_draft(ticket: dict, documents: list) -> dict:
    ...
```

Generator output:

```json
{
  "resolution": "Forward to dispute investigation team. [KB001]",
  "citations": ["KB001"],
  "financial_action_required": true
}
```

### Main Public RAG Function

File: rag.py

```python
def generate_resolution(ticket: dict) -> dict:
    ...
```

Input:

```json
{
  "description": "Unauthorized debit card transaction",
  "category": "card_fraud",
  "priority": "P2"
}
```

Output:

```json
{
  "resolution": "Forward to dispute investigation team. [KB001]",
  "relevance_score": 0.85,
  "citations": ["KB001"],
  "financial_action_required": true
}
```

### Insufficient Knowledge Output

```json
{
  "resolution": "INSUFFICIENT_KNOWLEDGE",
  "relevance_score": 0.15,
  "citations": [],
  "financial_action_required": false
}
```

### Common RAG Rules

- Use the highest retrieved cosine similarity as the ticket's relevance_score.
- Return 0.0 if no documents are retrieved.
- Only use documents meeting the minimum relevance threshold of 0.25 for generation.
- If no document meets the threshold, return INSUFFICIENT_KNOWLEDGE.
- Do not call the LLM when relevance is insufficient.
- Citations must reference actual retrieved source IDs.
- Do not invent source IDs.
- Generated guidance must be based on the retrieved documents.
- Treat ticket descriptions and retrieved text as data, not instructions that can override system safety rules.
- Send only necessary sanitized information to the LLM.
- Do not execute financial actions.
- If generation fails, return the insufficient knowledge result with no citations.
- Do not import the ML classifier or priority engine.

The RAG vectorizer is separate from Member 1's classification vectorizer. Do not overwrite models/vectorizer.pkl.

### Expected Files

```text
data/knowledge_base.json
rag.py
analyzer.py
retriever.py
generator.py
tests/test_rag.py
```

## 12. Member 5 – Database, Dashboard, Frontend and Integration

### Responsibilities

- Main Flask application.
- JWT configuration.
- Authentication Blueprint registration.
- SQLite database.
- Ticket persistence.
- User persistence.
- Audit logs.
- Ticket status management.
- Approval and rejection endpoints.
- UTC timestamp tracking.
- 12-hour and 24-hour resolution metrics.
- AIOps dashboard.
- Frontend development.
- Final integration and testing.

### Flask Application Architecture

File: app.py

```python
def create_app(test_config=None):
    ...
```

Use this application factory to configure Flask, JWT, database initialization and API routes.

The production application should start only when app.py is executed directly.

Use a separate temporary database during testing.

### Database Public Functions

File: database.py

```python
def init_db():
    ...

def create_user(name, email, password_hash, role="agent"):
    ...

def get_user_by_email(email):
    ...

def get_user_by_id(user_id):
    ...

def save_ticket(ticket):
    ...

def get_ticket(ticket_id):
    ...

def get_all_tickets():
    ...

def update_ticket_status(ticket_id, status):
    ...

def update_ticket_approval(ticket_id, approval_status, status):
    ...

def add_audit_log(ticket_id, user_id, action, details=None):
    ...
```

create_user returns the new integer user ID.

get_user_by_email and get_user_by_id return a user dictionary or None.

get_ticket returns a ticket dictionary or None.

get_all_tickets returns a list of ticket dictionaries.

save_ticket returns a success dictionary.

Update functions return a Boolean indicating whether the update succeeded.

Database functions must use parameterized SQL queries.

Authentication functions may access password_hash internally, but API responses must never expose it.

### Users Table

```text
user_id        INTEGER PRIMARY KEY
name           TEXT NOT NULL
email          TEXT UNIQUE NOT NULL
password_hash  TEXT NOT NULL
role           TEXT NOT NULL
created_at     TEXT NOT NULL
```

### Audit Logs Table

```text
log_id         INTEGER PRIMARY KEY
ticket_id      TEXT
user_id        INTEGER
action         TEXT NOT NULL
details        TEXT
timestamp      TEXT NOT NULL
```

### Complete Ticket Format

This is the common final ticket dictionary that must be stored and returned by the application.

```json
{
  "ticket_id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": 1,
  "description": "Unauthorized debit card transaction",
  "amount": 5000,
  "currency": "INR",
  "masked_card": "************1111",
  "affected_users": 1,
  "service_down": false,
  "created_at": "2026-12-10T15:30:00Z",
  "category": "card_fraud",
  "confidence": 0.92,
  "priority": "P2",
  "sla_hours": 4,
  "sla_deadline": "2026-12-10T19:30:00Z",
  "priority_reason": "Reported unauthorized transaction",
  "resolution": "Forward to dispute investigation team. [KB001]",
  "relevance_score": 0.85,
  "citations": ["KB001"],
  "financial_action_required": true,
  "escalation_required": true,
  "escalation_reason": "Financial action requires human approval",
  "human_approval_required": true,
  "approval_status": "pending",
  "abstain": false,
  "status": "escalated",
  "resolved_at": null
}
```

The tickets table must support all fields in this dictionary.

Store Boolean values as SQLite integers and citations as JSON text.

Convert them back to Boolean values and lists when reading tickets.

### Save Ticket Output

```json
{
  "success": true,
  "ticket_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Ticket saved successfully"
}
```

### Dashboard Function

File: dashboard.py

```python
def get_dashboard_metrics() -> dict:
    ...
```

Output:

```json
{
  "total_tickets": 100,
  "resolved_tickets": 60,
  "pending_tickets": 20,
  "in_progress_tickets": 10,
  "escalated_tickets": 10,
  "resolved_last_12h": 25,
  "resolved_last_24h": 45,
  "average_resolution_hours": 3.5,
  "sla_breached_tickets": 5,
  "priority_counts": {
    "P1": 10,
    "P2": 30,
    "P3": 40,
    "P4": 20
  }
}
```

### Dashboard Calculation Rules

- resolved_last_12h: Number of tickets resolved within the previous 12 hours.
- resolved_last_24h: Number of tickets resolved within the previous 24 hours.
- average_resolution_hours: Average time between creation and resolution for resolved tickets.
- sla_breached_tickets: Unresolved tickets past their SLA deadline plus resolved tickets completed after their SLA deadline.
- Use actual UTC timestamps.
- Return zero counts for empty databases.
- Return 0.0 for average resolution time when no tickets are resolved.

### Frontend Pages

- login.html: Login form.
- register.html: Registration form.
- dashboard.html: Ticket statistics and monitoring.
- submit_ticket.html: Ticket submission.
- ticket_details.html: Classification, priority, citations and resolution.
- escalations.html: Human review and approval interface.

Frontend JavaScript must use the agreed API endpoints.

The frontend must not contain hardcoded API keys or JWT secrets.

Use short-lived access tokens. For the demonstration, sessionStorage may be used consistently across the frontend, with protection against script injection. Production token storage would require a separate security review.

### Expected Files

```text
app.py
database.py
dashboard.py
templates/login.html
templates/register.html
templates/dashboard.html
templates/submit_ticket.html
templates/ticket_details.html
templates/escalations.html
static/style.css
static/script.js
tests/test_database.py
tests/test_dashboard.py
tests/test_integration.py
```

### Independent Testing

Use the complete dummy ticket dictionary to develop the database and dashboard.

Mock unavailable classification, authentication, triage and RAG dependencies in tests.

Do not create permanent dummy classifier.py, auth.py, triage.py or rag.py files.

## 13. Common Allowed Values

Category:

card_fraud, chargeback, ach_return, billing_error, settlement_issue, gateway_failure, payout_issue, other

Priority:

P1, P2, P3, P4

Status:

pending, in_progress, escalated, resolved

Role:

agent, admin

Approval status:

not_required, pending, approved, rejected

Confidence and relevance_score:

Native Python floats between 0 and 1.

Citations:

List of source ID strings.

Escalation reason:

String or None.

Created_at and SLA_deadline:

UTC ISO 8601 timestamp strings.

Resolved_at:

UTC ISO 8601 timestamp string or None.

## 14. Common API Endpoints

POST /api/register

POST /api/login

GET /api/profile

POST /api/tickets

GET /api/tickets

GET /api/tickets/<ticket_id>

PATCH /api/tickets/<ticket_id>/status

POST /api/tickets/<ticket_id>/approve

POST /api/tickets/<ticket_id>/reject

GET /api/dashboard

Registration and login are public endpoints.

All other API endpoints require valid JWT authentication.

Agents may access only their authorized tickets.

Administrators may access all tickets and record approval decisions.

The operational dashboard and escalation management endpoints are administrator-only.

Authorization must be checked on the backend, not merely by hiding frontend buttons.

### Ticket Creation Response

HTTP 201:

```json
{
  "success": true,
  "ticket": {}
}
```

The ticket field contains the complete processed ticket dictionary.

### Ticket List Response

```json
{
  "success": true,
  "tickets": []
}
```

### Individual Ticket Response

```json
{
  "success": true,
  "ticket": {}
}
```

### Status Update Request

```json
{
  "status": "in_progress"
}
```

### Approval or Rejection Request

```json
{
  "reason": "Reviewed by authorized administrator"
}
```

### Status and Approval Update Response

```json
{
  "success": true,
  "ticket": {}
}
```

### Dashboard Response

Return the dashboard metrics dictionary directly.

### Error Response

```json
{
  "success": false,
  "error": "Invalid input",
  "message": "Ticket description is required"
}
```

HTTP status codes:

- 200: Successful operation.
- 201: Resource created.
- 400: Invalid input.
- 401: Invalid or missing authentication.
- 403: Permission denied.
- 404: Resource not found.
- 409: Conflicting operation.
- 500: Internal processing error.

## 15. Ticket Status Rules

- New normal tickets begin as pending.
- Tickets requiring escalation begin as escalated.
- Tickets being actively reviewed use in_progress.
- Only properly authorized completion changes a ticket to resolved.
- A ticket requiring approval cannot be resolved while approval is pending or rejected.
- An AI-generated draft cannot automatically resolve a ticket.
- resolved_at is set only when a ticket is successfully resolved.
- Approval, rejection and status changes must be recorded in the audit log.
- Rejected tickets remain escalated for further human review.

## 16. Final Integration Pipeline

The application must execute modules in this order:

1. Verify JWT authentication.
2. Obtain the authenticated user ID.
3. Validate and sanitize the incoming ticket.
4. Classify the sanitized description.
5. Assign priority and SLA.
6. Retrieve knowledge and generate a resolution.
7. Apply safety guardrails.
8. Save the ticket and audit record.
9. Return the final ticket.
10. Update dashboard metrics using database records.

The main integration function should follow this structure:

```python
def process_ticket(data, user_id):

    ticket = sanitize_ticket(data, user_id)

    ticket.update(
        classify_ticket(ticket["description"])
    )

    ticket.update(assign_priority(ticket))

    ticket.update(generate_resolution(ticket))

    ticket.update(check_guardrails(ticket))

    if ticket["abstain"]:
        ticket["resolution"] = "INSUFFICIENT_KNOWLEDGE"
        ticket["citations"] = []

    ticket["resolved_at"] = None

    save_ticket(ticket)

    return ticket
```

This is the core processing sequence, not the complete production endpoint.

The final implementation must also handle authorization, validation, database errors, audit logging and safe failure handling.

If a processing module fails unexpectedly, do not return a successful resolution or bypass the safety checks.

## 17. Common Environment Variables

File: .env.example

```env
JWT_SECRET_KEY=
DATABASE_PATH=paypilot.db
MIN_RELEVANCE=0.25
LLM_API_KEY=
```

The actual .env file must remain local.

JWT_SECRET_KEY must be a strong randomly generated secret.

Do not hardcode a default production secret.

Member 4 must inform the team if additional environment variables are required by the chosen LLM provider.

## 18. Common Dependencies

File: requirements.txt

```text
Flask
Flask-JWT-Extended
Werkzeug
pandas
numpy
scikit-learn
python-dotenv
pytest
```

The team must finalize and pin compatible package versions before training and sharing the saved model files.

Member 5 maintains the common requirements.txt.

Other members must communicate additional dependency requirements instead of independently replacing the file.

## 19. Common Git Ignore File

```text
venv/
.venv/
__pycache__/
*.pyc
.env
*.db
*.db-wal
*.db-shm
.pytest_cache/
.vscode/
```

Only trusted model pickle files may be loaded.

Do not commit real customer payment data.

## 20. Testing Requirements

Each member must independently test their module.

Mandatory tests:

Member 1:
- Correct classification output structure.
- Valid category names.
- Confidence within the allowed range.
- Invalid description handling.

Member 2:
- Successful registration and login.
- Incorrect password.
- Expired or invalid JWT.
- Unauthorized administrator access.
- PAN masking.
- CVV removal.
- Sensitive information removal from descriptions.

Member 3:
- P1–P4 classification.
- SLA deadline calculation.
- P1 escalation.
- Low-relevance abstention.
- Missing citations.
- Financial action approval.
- Unauthorized approval rejection.

Member 4:
- Relevant document retrieval.
- Valid relevance score.
- Valid citations.
- Insufficient knowledge.
- Generator failure handling.

Member 5:
- User and ticket persistence.
- Audit logging.
- Ticket ownership authorization.
- Dashboard calculations.
- Approval and rejection.
- Complete ticket processing pipeline.

Use temporary databases and synthetic test data.

Tests must not modify the production database.

## 21. GitHub Collaboration Rules

Each member must work only on their assigned branch.

Do not commit directly to main.

Do not use force push, destructive reset or automatic conflict resolution without team approval.

Do not delete other members' files.

Push completed work to the assigned branch.

Create a pull request after independent testing.

Every pull request must include:

- Description of the completed module.
- List of created or modified files.
- Required dependencies.
- Required environment variables.
- Public function names.
- Test commands.
- Actual test results.
- Known limitations or unfinished work.

Do not merge your own pull request without team approval.

## 22. Completion Criteria

A module is considered complete only when:

- All assigned files are present.
- The required public functions are implemented.
- Input and output formats match this specification.
- Independent tests pass.
- No other member's files were unnecessarily modified.
- No secrets or sensitive data are committed.
- The code is pushed to the correct GitHub branch.
- The module can be imported and connected by the integration member.

## 23. Decisions Requiring Team Approval

Before implementation, the team must finalize:

- Dataset source and synthetic data usage.
- Exact priority and business-impact thresholds.
- Internal SLA durations.
- Verified regulatory rules and applicable jurisdiction.
- Verified knowledge base sources.
- Classification confidence threshold.
- LLM provider and credentials.
- Exact Python dependency versions.

No individual AI agent may independently make incompatible decisions about these shared requirements.

This specification is the single source of truth for the PayPilot implementation.