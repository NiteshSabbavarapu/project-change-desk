# Project Change Desk

A small web application for a fictional real-estate developer. A designer uploads a
revised project brief, AI lists what changed, a reviewer approves or rejects each
change, and Marketing and Sales see the approved changes and get in-app alerts.

Two independent organisations (Alpha and Beta) run on **one codebase and one
database**, and neither can see the other's data.

Built for the FUTÉ Full-Stack AI Developer Practical Assessment.

---

## 1. Submission summary

| Item | Value |
|---|---|
| Live URL | _to be added after deployment_ |
| Test accounts | `alpha_designer`, `alpha_reviewer`, `alpha_marketing`, `beta_reviewer` (password shared separately, never in this repository) |
| Hours spent | _to be filled in by the candidate_ |
| Incomplete features | See [Known limitations](#9-known-limitations) |

## 2. Tech stack

| Layer | Choice |
|---|---|
| Frontend | React 19 (Vite), React Router, axios, plain CSS |
| Backend | Python, Django 6, Django REST Framework |
| Database | PostgreSQL in the cloud, SQLite for local demo |
| AI | OpenAI Chat Completions, JSON output (`gpt-4o-mini` by default) |
| Auth | DRF token authentication |

## 3. Architecture

```
 Browser (React)                    Django REST API                     PostgreSQL
┌────────────────┐   HTTPS + token  ┌──────────────────────────┐        ┌──────────┐
│ Login          │ ───────────────► │ 1. Token authentication  │        │          │
│ Projects       │                  │ 2. Role check (403)      │ ─────► │ 8 tables │
│ Project detail │ ◄─────────────── │ 3. Organisation filter   │        │          │
│ Changes        │       JSON       │    on every query (404)  │        └──────────┘
│ Alerts         │                  │ 4. Business logic        │
└────────────────┘                  └────────────┬─────────────┘
                                                 │ server-side only
                                                 ▼
                                         ┌──────────────┐
                                         │  OpenAI API  │
                                         └──────────────┘
```

The OpenAI key lives only on the server. The browser never sees it and never
calls OpenAI directly.

### Workflow

```
Designer uploads v1 ──► saved (nothing to compare yet)
Designer uploads v2 ──► saved ──► AI compares v2 with v1
                                    ├─ success ──► changes saved as "pending"
                                    └─ failure ──► comparison "failed", Retry available
Reviewer ──► approve (comment optional per organisation) ──► alerts for affected departments
         └─► reject  (comment required)                  ──► kept in history only
Marketing / Sales ──► see approved changes and their own department's alerts
```

### Where things are

```
backend/
  config/settings.py        settings, all read from environment variables
  core/models.py            the 8 database tables
  core/views.py             every endpoint; OrgScopedMixin is the organisation wall
  core/permissions.py       role checks (IsDesigner, IsReviewer)
  core/services.py          file reading, OpenAI call, validation of the AI answer
  core/serializers.py       which fields are returned as JSON
  core/tests.py             automated tests
  core/management/commands/seed.py   creates Alpha, Beta, projects, test users
frontend/
  src/config.js             the backend address (one place)
  src/api/client.js         the single API client
  src/auth.jsx              login state and protected pages
  src/pages/                Login, Projects, ProjectDetail, Changes, Alerts
  src/components/           Layout, ChangeCard, shared states
sample_data/                the three synthetic documents from the brief
```

## 4. Database schema

The migration is in `backend/core/migrations/0001_initial.py`.

```
Organisation ─┬─ User
              └─ Project ── DocumentVersion ── Comparison ── Change ─┬─ ReviewDecision
                                                                     └─ Alert
```

| Table | Purpose | Key columns |
|---|---|---|
| Organisation | A client company (tenant) | name, slug, brand_color, require_comment_on_approve |
| User | Django user plus tenant and role | organisation, role (designer / reviewer / marketing / sales) |
| Project | A project of one organisation | organisation, name |
| DocumentVersion | One uploaded file, never overwritten | project, version_number, filename, content, uploaded_by, uploaded_at |
| Comparison | One AI run between two versions | from_version, to_version, status (pending / completed / failed), error_message, tokens_used |
| Change | One difference found by the AI | field_name, old_value, new_value, evidence_old, evidence_new, affected_departments, suggested_action, confidence, status |
| ReviewDecision | Approval history, append-only | change, reviewer, decision, comment, decided_at |
| Alert | In-app notification for a department | organisation, change, department, message |

Every tenant table carries an `organisation` column, so one rule isolates all
data: each query starts from `Model.objects.filter(organisation=request.user.organisation)`.

**SQLite to PostgreSQL:** no code change is needed. Set `DATABASE_URL` to a
PostgreSQL URL and run `python manage.py migrate`. Without `DATABASE_URL` the app
uses a local SQLite file.

## 5. API

All URLs are under `/api/` and need the header `Authorization: Token <token>`,
except login.

| Method | URL | Who | Purpose |
|---|---|---|---|
| POST | `/auth/login/` | anyone | Returns token, role and organisation |
| GET | `/auth/me/` | logged in | Current user |
| POST | `/auth/logout/` | logged in | Deletes the token |
| GET | `/projects/` | all roles | Projects of the user's organisation |
| GET | `/projects/{id}/` | all roles | One project |
| GET | `/projects/{id}/versions/` | all roles | Version history |
| POST | `/projects/{id}/versions/` | designer | Upload TXT or PDF; runs the AI comparison |
| GET | `/versions/{id}/` | all roles | Full text of one version |
| GET | `/projects/{id}/comparisons/` | all roles | AI runs and their status |
| POST | `/comparisons/{id}/retry/` | designer | Re-run a failed comparison |
| GET | `/changes/?status=&project=` | all roles | Changes (Marketing and Sales get approved only) |
| GET | `/changes/{id}/` | all roles | One change with decision history |
| POST | `/changes/{id}/approve/` | reviewer | Approve; creates alerts |
| POST | `/changes/{id}/reject/` | reviewer | Reject; comment required |
| GET | `/alerts/` | all roles | Alerts (Marketing and Sales get their department only) |

## 6. Security

- **Organisation isolation.** `OrgScopedMixin` in `core/views.py` is the only way
  views read data, and it always filters by the user's organisation. A record of
  another organisation returns **404**, so its existence is not revealed.
- **Role permissions on the server.** Upload needs the designer role; approve and
  reject need the reviewer role. A wrong role returns **403**. The UI also hides
  these controls, but that is for tidiness only.
- **Approval cannot be bypassed.** There is no edit or delete endpoint for a
  change. Its status moves only through approve or reject, only from `pending`,
  inside a database transaction with a row lock, so two reviewers cannot decide
  the same change.
- **Secrets.** The Django secret key, database URL, OpenAI key and seed password
  come from environment variables. `.env` files are git-ignored.
- **Other.** Login is rate-limited (10 per minute). CORS allows only the
  configured frontend address. Uploads are limited to `.txt` and `.pdf`, 2 MB,
  and 20,000 characters of text.

## 7. AI usage in the application

- Both versions are sent to OpenAI with a fixed system prompt that asks for JSON
  only: field name, old value, new value, evidence from each version, affected
  departments, suggested action and a confidence label.
- **The AI's answer is not trusted.** `parse_ai_changes` in `core/services.py`:
  - rejects invalid JSON or the wrong shape (the comparison is marked failed);
  - drops unknown departments and items where old and new values are equal;
  - checks that each quoted evidence line really appears in the stored document.
    If it does not, the change is labelled **uncertain** so the reviewer is warned.
- Nothing the AI returns becomes visible to Marketing or Sales until a human
  reviewer approves it.
- The prompt tells the model to treat document text as data and ignore
  instructions inside it.
- **Failures.** A timeout, rate limit, bad key or unreadable answer never crashes
  the request. The upload is kept, the comparison is saved as `failed` with a
  message, and the designer can press Retry.

### Approximate API cost

One comparison of the sample documents uses roughly 700 to 800 tokens in total
(prompt, both documents and the answer). With `gpt-4o-mini` that is well under
USD 0.001 per comparison; check OpenAI's current price list for exact figures.
`tokens_used` is stored on every comparison so real usage can be measured.

Cost controls in place: the 20,000-character document limit, one automatic
retry at most, a 30-second timeout, and a comparison only runs on upload or on a
manual retry by a designer.

## 8. Running locally

Requirements: Python 3.12+, Node 20+.

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in the values
python manage.py migrate
python manage.py seed       # creates Alpha, Beta, projects and test users
python manage.py runserver
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev                 # http://localhost:5173
```

### Environment variables

Backend (`backend/.env`):

| Name | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Django secret key |
| `DJANGO_DEBUG` | `True` locally, `False` in the cloud |
| `BACKEND_BASE_URL` | Public address of the API, e.g. `http://localhost:8000` |
| `FRONTEND_BASE_URL` | Public address of the frontend, e.g. `http://localhost:5173` |
| `DATABASE_URL` | PostgreSQL URL; leave unset to use SQLite |
| `OPENAI_API_KEY` | OpenAI key (server only) |
| `OPENAI_MODEL` | Model name, default `gpt-4o-mini` |
| `OPENAI_TIMEOUT_SECONDS` | Timeout for the AI call, default `30` |
| `SEED_USER_PASSWORD` | Password given to the seeded test accounts |

Frontend (`frontend/.env`):

| Name | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Address of the API, e.g. `http://localhost:8000` |

Allowed hosts, CORS and CSRF origins are derived from the two base URLs, so
moving from local to cloud means changing only these addresses.

### Tests

```bash
cd backend
source venv/bin/activate
python manage.py test
```

17 tests in three groups. OpenAI is replaced with a fake in tests, so they need
no key and cost nothing.

| Group | Examples |
|---|---|
| Access control | Beta cannot reach Alpha data by direct URL; a non-reviewer cannot approve; Marketing sees approved changes only |
| Workflow | Upload, compare, approve, alert; AI timeout keeps the upload and allows retry; invalid files are rejected |
| AI parsing | Bad JSON is rejected; an invented change is marked uncertain |

### Resetting demo data

```bash
python manage.py seed --reset
```

Deletes all uploaded documents, changes, decisions and alerts, and keeps the
organisations, projects and users.

## 9. Known limitations

- **Not deployed yet.** The cloud deployment and live URL are still to be done.
- **Real OpenAI output is unverified.** The comparison has been exercised with a
  faked AI answer in tests and with a hand-written stand-in answer in the
  browser, not yet with a live API key.
- **The AI call runs inside the upload request.** The user waits for it. A
  production version would use a background queue (for example Celery) and
  show progress.
- **Each version is compared with the previous upload,** not with the last
  approved state. If a change is rejected, the next comparison still uses the
  rejected version as its baseline.
- **Alerts have no read or unread state.**
- **No Sales test user is seeded.** The role exists and Sales alerts are
  created, but only the four accounts named in the brief are seeded.
- **No user or organisation management screens.** Organisations and users are
  created by the seed command or Django admin.
- **Scanned PDFs are not supported** (no OCR); only text-based PDFs work.
- **The token is stored in browser local storage.** An HttpOnly cookie would be
  safer against script injection.
- **No pagination** on lists.

## 10. Onboarding another organisation

No code is copied. A new organisation is one row in `Organisation` (name, slug,
brand colour, approval setting) plus its users and projects. Beta is onboarded
this way by the seed command: it has its own colour and requires a comment on
approval, while Alpha does not. The same approach holds for 100 organisations;
at that scale the next steps would be database indexes on `organisation`, an
admin screen for onboarding, and per-organisation usage limits for AI calls.

## 11. Deployment (planned)

1. Create a managed PostgreSQL database and set `DATABASE_URL`.
2. Deploy `backend/` as a Python web service:
   `pip install -r requirements.txt`, `python manage.py migrate`,
   `python manage.py seed`, then `gunicorn config.wsgi`.
3. Set all backend environment variables, with `DJANGO_DEBUG=False`.
4. Build `frontend/` with `VITE_API_BASE_URL` set to the API address and host
   the `dist/` folder as a static site.
5. Set `BACKEND_BASE_URL` and `FRONTEND_BASE_URL` to the two public addresses.

## 12. AI assistance and third-party code

- **AI coding assistant.** This project was built with substantial help from
  Claude (Anthropic) through Claude Code, covering the data model, API, tests,
  frontend and this README. Commits carry a `Co-Authored-By` line.
- **Third-party libraries.** Django, Django REST Framework, django-cors-headers,
  openai, pypdf, python-dotenv, psycopg, dj-database-url, gunicorn, whitenoise;
  React, React Router, axios, Vite. All are open source and listed in
  `backend/requirements.txt` and `frontend/package.json`.
- No other third-party code was copied in.
