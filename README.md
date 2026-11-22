## BAUST Saidpur academic options

The `init-academic-options` command seeds the 10 BAUST Saidpur departments and the eight semesters (1-1 through 4-2). Courses are added separately with `flask add-course` and linked to their semester. Course choices on the question form and search form are filtered dynamically by the selected department and semester using `/api/v1/courses?department_id=...&semester_id=...`.

BAUST departments configured:
- Computer Science and Engineering (CSE)
- Electrical and Electronic Engineering (EEE)
- Mechanical Engineering (ME)
- Industrial and Production Engineering (IPE)
- Civil Engineering (CE)
- Information and Communication Technology (ICT)
- Business Administration
- Accounting and Information Systems (AIS)
- English
- Arts and Sciences

# Anonymous Doubt-Solving Platform

A Flask-based academic Q&A application built from the supplied class and sequence diagrams. It supports verified accounts, profiles, anonymous questions/answers/comments, academic categorization, search, answers, threaded comments, answer voting, saved questions, activity history, and accepted answers/solved status.

## 1. Requirements and implementation assumptions

The supplied diagrams define the core workflows and entities. A few implementation details are not specified, so this project uses these explicit assumptions:

- One user has one profile and one current department/semester.
- A question has one primary department, semester, and course. The selected course must belong to the selected department.
- Public anonymity hides the author's name, but the true user ID remains stored for ownership and security checks.
- Answers and comments have their own anonymity switches, matching the class diagram's fields.
- A user can have one current vote per answer (`+1` or `-1`); voting again with the same value removes the vote, and changing the value updates it.
- Only the question owner can accept an answer. One answer can be accepted per question.
- Deletion is soft deletion so discussion history and references are not destroyed.
- Verification codes are six digits and expire after 10 minutes.
- SQLite is the default for local development. PostgreSQL is supported through `DATABASE_URL` for deployment.
- SMTP is used when configured. If SMTP is not configured, the verification code is printed to the terminal. This development fallback must not be used in production.

The initial release intentionally does not add mentors, instructor accounts, AI answers, direct messaging, or an admin/moderation dashboard because those are not defined by the source diagrams.

## 2. Technology choices

- **Flask:** lightweight Python web framework; suitable for a modular monolith.
- **Jinja templates + responsive CSS:** simple server-rendered UI, avoiding an unnecessary frontend build chain.
- **SQLAlchemy + Flask-Migrate:** relational models, constraints, and schema migrations.
- **SQLite locally / PostgreSQL in deployment:** relational data needs foreign keys, transactions, and uniqueness constraints.
- **Flask-Login:** session-based authentication.
- **Flask-WTF:** form validation and CSRF protection.
- **Werkzeug scrypt password hashing:** password hashes rather than plaintext credentials.
- **Flask-Limiter:** basic rate limiting for sensitive authentication endpoints.

## 3. Features

1. Registration with duplicate-email checking and academic affiliation.
2. Email verification and verified-only login.
3. Profile viewing and editing.
4. Department, semester, and course reference data.
5. Create, edit, and soft-delete owned questions.
6. Anonymous question, answer, and comment display.
7. Keyword search and department/semester/course filters.
8. Answers, question comments, answer comments, and comment replies.
9. Upvotes/downvotes with a maintained answer score.
10. Save/unsave questions.
11. Question activity history.
12. Accept an answer and mark a question solved.
13. REST API for question listing, detail, creation, and academic reference data.

## 4. Project structure

```text
anonymous_doubt_solving/
├── app/
│   ├── __init__.py          # Application factory and extensions
│   ├── models.py            # SQLAlchemy entities and constraints
│   ├── auth.py              # Registration, verification, login/logout
│   ├── main.py              # Home, profile, saved items, history
│   ├── questions.py         # Questions, search, answers and question comments
│   ├── interactions.py      # Votes, saves, replies, accepted answers
│   ├── api.py               # REST API
│   ├── utils.py             # Ownership, verified-user and history helpers
│   ├── services/email_service.py
│   ├── templates/           # Jinja pages
│   └── static/style.css
├── migrations/              # Flask-Migrate/Alembic migration directory
├── tests/
├── config.py
├── run.py
├── requirements.txt
├── .env.example
└── README.md
```

## 5. Installation and local setup

### Windows PowerShell

```powershell
cd anonymous_doubt_solving
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

### macOS / Linux

```bash
cd anonymous_doubt_solving
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set a strong secret key. Example:

```env
SECRET_KEY=use-a-long-random-value-generated-for-this-installation
DATABASE_URL=sqlite:///doubt_solving.db
FLASK_DEBUG=1
```

Generate a secret key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## 6. Database initialization and migrations

For a fresh local database, create the tables and initialize department/semester options (no demo content):

```bash
flask --app run.py db init
flask --app run.py db migrate -m "Initial schema"
flask --app run.py db upgrade
flask --app run.py init-academic-options
```

`db init` is needed only once per repository checkout if the migrations directory has not yet been initialized. After changing models, run:

```bash
flask --app run.py db migrate -m "Describe schema change"
flask --app run.py db upgrade
```

For a quick disposable development database without migration history, you can also create tables through a Flask shell:

```bash
flask --app run.py shell
```

```python
from app.extensions import db
db.create_all()
```

Use migrations for shared development and production environments.

## 7. Run the application

```bash
python run.py
```

Open http://127.0.0.1:5000.

The updated project does not create demo accounts or sample questions. Initialize academic options with the command above, then add real courses with the `add-course` command.

## 8. Email verification

Without SMTP configuration, registration verification codes are printed in the terminal as `[DEVELOPMENT EMAIL]`. This makes local development possible without an email account.

To enable SMTP, configure `.env`:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-smtp-username
SMTP_PASSWORD=your-smtp-password
SMTP_FROM=noreply@your-domain.example
SMTP_USE_TLS=true
```

Use an application-specific SMTP credential. Do not commit `.env` or credentials to source control.

Optional university email-domain restriction:

```env
ALLOWED_EMAIL_DOMAINS=university.edu.bd,baust.edu.bd
```

When this setting is empty, any syntactically valid email domain is accepted.

## 9. REST API

Base path: `/api/v1`

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/questions` | List/search/filter questions |
| GET | `/questions/{id}` | Retrieve a question and answers |
| POST | `/questions` | Create a question (verified session required) |
| PUT | `/questions/{id}` | Edit an owned question (verified session required) |
| GET | `/departments` | List departments |
| GET | `/semesters` | List semesters |
| GET | `/courses?department_id=1` | List courses, optionally filtered |

Example public request:

```bash
curl "http://127.0.0.1:5000/api/v1/questions?q=compiler&department_id=1"
```

Example authenticated API request: use the browser session cookie and CSRF token for state-changing requests. The API uses the same Flask session authentication as the web interface.

Create-question JSON:

```json
{
  "title": "How does lexical analysis work?",
  "body": "Explain how a lexer converts source code into tokens.",
  "department_id": 1,
  "semester_id": 5,
  "course_id": 1,
  "is_anonymous": true
}
```

The create endpoint returns `201` on success, `400` for missing fields, and `422` for invalid content or academic references.

## 10. Testing

Run automated tests:

```bash
pytest -q
```

The tests cover home-page rendering, authenticated question creation, anonymous public display, answer acceptance/solved status, vote score updates, and search.

## 11. Production deployment checklist

Before deploying:

1. Set a unique, high-entropy `SECRET_KEY`.
2. Use PostgreSQL and a restricted database user.
3. Configure SMTP; do not use console verification codes.
4. Set `COOKIE_SECURE=true` behind HTTPS.
5. Set `FLASK_DEBUG=0`.
6. Use a production WSGI server such as Gunicorn (`gunicorn run:app`).
7. Configure a reverse proxy with HTTPS and request-size limits.
8. Set a shared rate-limit backend such as Redis (`RATELIMIT_STORAGE_URI=redis://...`) for multi-worker deployment.
9. Run migrations before application startup.
10. Remove or change the demo account and demo credentials.
11. Configure database backups and test restore procedures.
12. Monitor logs and SMTP failures; do not log passwords or verification codes.
13. Set an appropriate privacy notice and retention policy.

Example production command:

```bash
gunicorn --workers 3 --bind 0.0.0.0:8000 run:app
```

## 12. Security notes and known boundaries

- Passwords are stored as Werkzeug scrypt hashes.
- CSRF protection is enabled for browser forms.
- Session cookies are HTTP-only and SameSite=Lax; enable Secure cookies under HTTPS.
- Sensitive authentication endpoints have basic rate limits. Configure Redis-backed limits for multiple workers.
- Ownership is checked server-side for question edits, deletion, and answer acceptance.
- Anonymous authors are never returned by the public question API; templates display `Anonymous` when the relevant anonymity flag is enabled.
- Voting is constrained to `-1` or `+1` and unique per user/answer pair. Users cannot vote on their own answers.
- User text is rendered with Jinja autoescaping. Do not mark arbitrary user content as safe HTML.
- This is a complete runnable application baseline, but a real production launch still requires environment-specific review, SMTP testing, database backup configuration, deployment hardening, and security testing.

## 13. Source diagram traceability

| Source diagram concept | Implemented in |
|---|---|
| User / VerificationToken | `models.py`, `auth.py`, `email_service.py` |
| Profile | `models.py`, `main.py`, profile templates |
| Department / Semester / Course | `models.py`, `cli.py`, question form |
| Question / anonymous flag / solved flag | `models.py`, `questions.py`, question templates |
| Question owner check | `utils.py`, `questions.py`, `interactions.py` |
| Answer / accepted answer / score | `models.py`, `interactions.py`, detail template |
| Comment / replies / anonymity | `models.py`, `questions.py`, `interactions.py` |
| Vote / upvote / downvote | `models.py`, `interactions.py` |
| SavedQuestion | `models.py`, `interactions.py`, `main.py` |
| QuestionHistory | `models.py`, `utils.py`, question/interactions routes |
| SearchService | `questions.py`, `api.py` |
| Combined sequence workflow | Auth, question, interaction, and history modules |

### Docker Compose (PostgreSQL)

1. Copy `.env.example` to `.env` and set `SECRET_KEY` to a random value.
2. Start the containers: `docker compose up --build -d`.
3. Initialize and apply migrations inside the web container:

```bash
docker compose exec web flask --app run.py db init
docker compose exec web flask --app run.py db migrate -m "Initial schema"
docker compose exec web flask --app run.py db upgrade
docker compose exec web flask --app run.py init-academic-options
```

4. Open http://localhost:8000. For a real deployment, change the example PostgreSQL password in `docker-compose.yml`, use a secrets manager, and put the application behind an HTTPS reverse proxy. The sample Compose file is a starting point, not a complete public-internet deployment topology.


## Multi-department questions and Gmail verification

The platform supports CSE, ME, EEE, CE, ENG, and BBA. The `init-academic-options` command adds these department records and the eight semesters. No placeholder course catalogue or GENERAL course is created. Every question must use a real course linked to the selected department and semester.

### Allow university email and Gmail

Registration and login accept any syntactically valid email address, including university addresses (such as `.edu` / `.edu.bd`) and personal Gmail addresses. The user must verify ownership of that address before logging in.

### Configure real Gmail verification delivery

1. Enable 2-Step Verification on the Gmail account that will send verification messages.
2. Create a Google App Password for this application (use the 16-character app password, not the normal Gmail password).
3. Copy `.env.example` to `.env` and set:

   ```env
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USERNAME=yourgmail@gmail.com
   SMTP_PASSWORD=your-16-character-google-app-password
   SMTP_FROM=yourgmail@gmail.com
   SMTP_USE_TLS=true
   ```

4. Restart the Flask application. Registration sends a six-digit code to the address entered by the student. Codes expire after 10 minutes and must be entered before login.

For automated tests or explicit local debug mode, the code is printed to the terminal instead of sending a real email. A non-debug deployment without SMTP credentials fails delivery rather than pretending an email was sent. Never commit `.env` or share the Gmail App Password.


## Course-code validation and course setup

Course codes are normalized to uppercase and validated against the selected department and semester. Prefixes are CSE, ME, EEE, CE, ENG, and BBA. Semester digits are 11, 12, 21, 22, 31, 32, 41, or 42, followed by exactly two sequence digits. Example: CSE3110 for semester 3-1, ME1101 for semester 1-1.

Add a course after confirming its official code and offering:

```bash
flask --app run.py add-course --department "Computer Science and Engineering" --code CSE3110 --title "Compiler Design" --semester 3-1
```

For a course already in the catalogue, link an additional confirmed offering:

```bash
flask --app run.py assign-course-semester --department "Computer Science and Engineering" --code CSE3110 --semester 3-1
```

To clean old demo/sample and placeholder records, back up the database first and then run:

```bash
flask --app run.py clean-demo-data --confirm
```

This removes the demo account, sample question, and placeholder courses (`CAT-*`, `GENERAL`, `CSE0000`) with questions attached to those placeholders.
