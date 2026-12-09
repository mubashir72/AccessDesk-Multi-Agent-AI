# AccessDesk

### Multi-agent AI customer support for small online stores

AccessDesk turns informal customer complaints into trackable support cases. A customer can describe a damaged delivery in English or Roman Urdu, and three focused AI agents help identify the order, explain the relevant replacement policy, and collect missing evidence for human review.

> **Hackathon project:** Generative AI and Agentic AI · 1-day build  
> All stores, customers, orders, policies, and examples in this project are fictional demo data.

## The problem

Small online stores repeatedly handle the same support workflow: find an order, check the policy, ask for missing photos, summarize the complaint, and prevent duplicate requests. This manual process is slow for staff and frustrating for customers—especially when customers naturally communicate in a mix of English and Roman Urdu.

AccessDesk automates the preparation and tracking of a support case while keeping every consequential decision in trusted backend code or with a human staff member.

## What AccessDesk does

- Understands informal complaints in English and Roman Urdu.
- Keeps customer and reviewer workflows separated through backend authorization.
- Provides welcoming public Home, About, and Contact pages before authentication.
- Extracts the order number, issue, description, and requested resolution.
- Verifies that the order belongs to the signed-in customer.
- Retrieves relevant policy passages and shows traceable citations.
- Checks the exact seven-day replacement window in backend code.
- Requests missing details or photo evidence one item at a time.
- Detects an existing active case before creating another one.
- Creates a tracked case automatically once the customer's order and issue are verified.
- Gives customers a tracking number and reviewers a private review dashboard.
- Stores new evidence durably in Firestore instead of Render's ephemeral disk.

## Core principle: AI understands, the backend decides

AccessDesk uses AI for language understanding and communication—not for authorization or irreversible actions.

| AI agents | Trusted backend |
| --- | --- |
| Understand English and Roman Urdu | Authenticates users and enforces roles |
| Extract complaint details | Verifies order ownership |
| Ask focused follow-up questions | Calculates dates and applies exact policy rules |
| Explain retrieved policy passages | Validates required fields before decisions |
| Draft a factual case summary | Prevents duplicates and ensures idempotency |
| Explain the next step | Writes cases and controls status transitions |

The AI cannot approve a replacement, issue a refund, bypass a policy rule, or change a case status. Human reviewers make the final decision.

## How it works

1. The customer creates an account or signs in, then describes the problem.
2. The **Customer Intake Agent** extracts complaint details, while the backend verifies the order and its owner.
3. Once the backend verifies the customer's order and meaningful issue details, it atomically creates one tracked case (for example `AD-2026-0001`) and puts it in the reviewer queue.
4. The **Policy Agent** explains the policy and identifies missing information; the customer can add details and evidence to the same case.
5. The **Resolution Agent** checks duplicates and prepares a preview. A reviewer can request more information, approve only when required evidence is present, or decline.

## The agent team

| Agent | Responsibility | Allowed tools |
| --- | --- | --- |
| Customer Intake Agent | Detect language, extract details, ask one focused question, and draft a factual summary | `get_order_details`, `save_request_draft` |
| Policy Agent | Retrieve policy passages, cite their IDs, explain requirements, and check completeness | `search_policy`, `check_request_completeness` |
| Resolution Agent | Find existing cases, prepare a preview, and report status; only backend code creates the tracked case | `find_existing_case`, guarded `create_support_case`, `get_case_status` |

A deterministic stage router runs only the agent needed for the current step. Agent memory is disabled, execution is capped, and durable workflow state lives in the database.

## Architecture

```text
┌──────────────────────┐
│ React + Vite client  │
└──────────┬───────────┘
           │ Firebase ID token
           ▼
┌──────────────────────┐       ┌────────────────────────┐
│ FastAPI backend      │──────▶│ Plain Python services  │
│ auth + route guards  │       │ rules, validation, I/O │
└──────────┬───────────┘       └──────────┬─────────────┘
           │                              │
           │ controlled agent stages      ├── Firestore
           ▼                              └── Firestore attachment chunks
┌──────────────────────┐
│ CrewAI agents        │──────▶ Groq (`openai/gpt-oss-120b`)
│ scoped tools only    │
└──────────────────────┘
```

The browser uses Firebase Authentication and writes only its own `users/{uid}`
profile metadata under restrictive Firestore rules. Orders, cases, drafts, and
other application data pass through FastAPI authorization and validation.

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| Authentication and database | Firebase Auth, Cloud Firestore |
| Agent orchestration | CrewAI with controlled sequential stages |
| Language model | Groq `openai/gpt-oss-120b` |
| Policy retrieval | Local BM25 with `rank_bm25` |
| Attachments | Firestore byte chunks and metadata (demo scale) |

## Demo scenarios

- **Complete request:** a Roman Urdu complaint becomes a cited preview and one automatically tracked support case.
- **Incomplete request:** the assistant asks for missing information and photo evidence.
- **Repeated complaint:** the existing active case is returned instead of creating a duplicate.
- **Outside policy window:** the rule is explained and the request is routed to staff without promising approval.

Example customer message:

> Mera headphone damaged aya hai, replacement chahiye.

## Safety and reliability

- Firebase ID tokens and custom `customer` / `staff` / `reviewer` role claims protect every route except `/health`.
- Ownership checks prevent customers from accessing another customer's orders, drafts, cases, or files.
- A Firestore transaction combines case creation, duplicate locking, idempotency, event logging, and tracking-number allocation.
- Automatic case creation requires backend-verified order ownership and issue details. The legacy manual submit endpoint still requires confirmation.
- Required information is validated outside the LLM.
- Policy citations must be a subset of passages actually retrieved.
- Uploaded files are limited to JPG, PNG, or PDF, up to 5 MB each and three per draft. New files are stored in bounded Firestore chunks; this is a demo-scale storage choice.
- Rate limits and model failures preserve the draft and never show a false success.
- Prompt-injection text is treated as untrusted customer data.
- Reviewer actions follow a validated case-status state machine; approval requires replacement details and image evidence.

## Case lifecycle

```text
Draft → Submitted → Under Review ─┬→ Needs Information → Under Review
                                  ├→ Approved → Closed
                                  └→ Declined → Closed
```

Customers cannot change case status. Invalid transitions return `409 Conflict`. Incomplete cases can be reviewed but cannot be approved until required evidence is present.

## Project structure

```text
AccessDesk-Multi-Agent-AI/
├── backend/
│   ├── app/
│   │   ├── agents/       # Intake, policy, resolution, and stage router
│   │   ├── data/         # Fictional policy document
│   │   ├── routers/      # Customer, staff, chat, and file endpoints
│   │   ├── services/     # Deterministic business rules and persistence
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── eval/             # English and Roman Urdu evaluation set
│   ├── tests/
│   ├── seed.py
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── api/
│       ├── components/
│       ├── mocks/
│       └── pages/
├── .env.example
├── AccessDesk PRD.md
└── README.md
```

Important entry points:

- `backend/app/main.py` creates the FastAPI application.
- `backend/app/routers/` contains authenticated HTTP routes.
- `backend/app/services/` contains deterministic business rules and Firestore operations.
- `backend/app/schemas.py` defines API and persistence models.
- `backend/tests/` contains unit and integration-style tests.
- `frontend/src/main.jsx` starts the React application.
- `frontend/src/app/App.jsx` composes providers and routing.
- `frontend/src/app/routes.jsx` defines public and role-aware routes.
- `frontend/src/api/client.js` is the boundary between mock/live API behavior.
- `frontend/src/components/` contains reusable UI and workflow components.
- `frontend/src/pages/` contains public, customer, and staff screens.
- `frontend/src/mocks/` contains fictional development fixtures.

## Local setup

The commands below set up the implemented backend and frontend locally.

### Prerequisites

- Python 3.11–3.13 (CrewAI does not currently support Python 3.14)
- Node.js 20+
- A Firebase project with Firestore and Firebase Authentication enabled
- A Firebase Admin service-account credential
- A Groq API key for live agent calls

### 1. Configure environment variables

Copy `.env.example` to `.env` and provide the required values:

```env
GROQ_API_KEY=
GROQ_MODEL=groq/openai/gpt-oss-120b
LLM_MODE=mock

FIREBASE_PROJECT_ID=
GOOGLE_APPLICATION_CREDENTIALS=
UPLOAD_DIR=./backend/uploads
CORS_ORIGIN=http://localhost:5173

VITE_FIREBASE_API_KEY=
VITE_FIREBASE_AUTH_DOMAIN=
VITE_FIREBASE_PROJECT_ID=
VITE_FIREBASE_APP_ID=
VITE_API_URL=http://localhost:8000
VITE_USE_MOCKS=false
```

Keep service-account files and API keys out of version control.
`UPLOAD_DIR` is used only for older local-file attachments; new uploads are stored in Firestore.

In Firebase Console, configure **Authentication → Sign-in method** with:

- **Email/Password**, including **Email link (passwordless sign-in)**
- **Google**, with a project support email selected

Under **Authentication → Settings → Authorized domains**, keep `localhost` for
local development and add the deployed frontend domain before production use.
Email sign-in links return to `/auth/finish` on the same frontend origin from
which they are requested. The app sets this action URL through the Firebase SDK.
Publish [firestore.rules](firestore.rules) in **Firestore Database → Rules** before
testing sign-in; it permits users to create and read their own profile while
protecting backend-owned role fields. Configure the verification and password
reset email templates in **Authentication → Templates**.

### 2. Create and activate the backend virtual environment

Run these commands from the repository root. Use Python 3.11, 3.12, or 3.13;
CrewAI does not currently support Python 3.14.

Windows PowerShell:

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, you can run the virtual-environment interpreter
directly as `.\.venv\Scripts\python.exe` instead.

macOS or Linux:

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The active shell should now show `(.venv)`. Use `deactivate` when you want to
leave the environment.

### 3. Seed Firebase demo data

For a new, dedicated demo Firebase project, set `SEED_USER_PASSWORD` and a
different `SEED_REVIEWER_PASSWORD` in `.env`
and run this once from `backend/`:

```powershell
python seed.py --reset --confirm-project YOUR_FIREBASE_PROJECT_ID
```

Replace the placeholder with the exact `FIREBASE_PROJECT_ID`. The `--reset`
option deletes AccessDesk application documents in that project, so do not use it
against a project containing real data. Remove the seed password from deployment
configuration after seeding.

Seeded demo accounts are marked email verified. If you seeded them before this
change, run `python seed.py --confirm-project YOUR_FIREBASE_PROJECT_ID` without
`--reset` to update the demo accounts and data.

To provision only the fictional reviewer account without changing orders or
other demo users, run from `backend/`:

```powershell
python seed.py --reviewer-only --confirm-project YOUR_FIREBASE_PROJECT_ID
```

Sign in with `reviewer@demo.accessdesk.app` and the privately configured
`SEED_REVIEWER_PASSWORD`. Ordinary signup cannot assign the reviewer role. Sign
out and back in after provisioning to receive a fresh Firebase ID token.

To add an isolated fictional customer named Mubashir with four sample orders,
run `python seed_mubashir.py --confirm-project YOUR_FIREBASE_PROJECT_ID` from
`backend/`. Sign in as `mubashir@demo.accessdesk.app` using the password set in
`SEED_USER_PASSWORD`. This command is safe to rerun and does not reset other
demo accounts or orders. Use `--check` for a read-only existence check.

### 4. Start the backend

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

The API is available at `http://localhost:8000`. Check `/health` or open the
interactive API documentation at `http://localhost:8000/docs`.

### 5. Start the frontend

In a second terminal:

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm dev
```

Open `http://localhost:5173`.

Vite loads the shared repository-root `.env` through
`frontend/vite.config.ts`.

For fixture-backed API development, use `VITE_USE_MOCKS=true`; Firebase sign-in
and Firestore profile sync are still required. To exercise real Firebase and
FastAPI without consuming Groq allowance, use
`VITE_USE_MOCKS=false` with `LLM_MODE=mock`. For the fully integrated flow, use
`VITE_USE_MOCKS=false` with `LLM_MODE=live`.

## API overview

All routes require a Firebase Bearer token except `/health`.

| Method and route | Role | Purpose |
| --- | --- | --- |
| `GET /me` | Any | Return the signed-in user's profile and role |
| `POST /auth/register` | New Firebase user | Enroll the authenticated identity as a customer |
| `GET /orders` | Customer | List the customer's orders |
| `POST /chat` | Customer | Run the agent needed for the current draft stage |
| `POST /drafts/{id}/attachments` | Customer | Upload supporting evidence to Firestore |
| `GET /drafts/active` | Customer | Restore the latest in-progress request |
| `GET /drafts/{id}` | Customer | Return the draft and request preview |
| `POST /drafts/{id}/submit` | Customer | Legacy confirmation route; normal chat creates a case automatically |
| `GET /cases` | Customer | List the customer's cases |
| `POST /cases/{id}/reply` | Customer | Reply to a staff information request |
| `GET /staff/cases` | Staff or reviewer | Search and filter all cases |
| `PATCH /staff/cases/{id}/status` | Staff or reviewer | Apply a valid case transition |
| `POST /staff/cases/{id}/comments` | Staff or reviewer | Record a review comment |
| `GET /files/{attachmentId}` | Owner, staff, or reviewer | Retrieve authorized evidence |

API errors use a consistent shape:

```json
{
  "code": "string",
  "message": "string"
}
```

## Evaluation and testing goals

The evaluation set contains 15 labelled fictional complaints: six English, six Roman Urdu, and three vague or mixed-language examples. The final project should report measured—not estimated—results for:

- complaint-field extraction accuracy;
- missing-item detection;
- policy-citation validity;
- duplicate prevention under concurrent submission;
- case creation only after verified order ownership and meaningful issue details;
- prompt-injection resistance;
- authorization and ownership isolation.

## Development guidelines

- Reuse components from `frontend/src/components/ui/` and
  `frontend/src/components/shared/` before introducing another primitive.
- Keep mock/live API behavior in `frontend/src/api/client.js`; pages should not
  define alternate backend endpoints.
- Keep browser Firestore access limited to the signed-in user's profile
  metadata. Orders, cases, and drafts must use authenticated FastAPI endpoints.
- Keep customer-facing text concise, sentence case, and accessible.
- Every data screen should provide loading, empty, error, and retry states.
- Treat model output and customer-supplied prompt content as untrusted input.
- Preserve backend role, ownership, validation, and deterministic policy checks.
- Never commit `.env`, Firebase service-account files, API keys, or tokens.

## Verification commands

Run backend checks from `backend/`:

```bash
python -m pytest
python -m ruff check app tests seed.py
python -m mypy app seed.py --ignore-missing-imports
```

Run frontend checks from `frontend/`:

```bash
pnpm install --frozen-lockfile
pnpm test
pnpm exec tsc --noEmit
pnpm build
pnpm format:check
```

Run agent evaluation from `backend/`:

```bash
python eval/run_eval.py --mode mock
# Requires GROQ_API_KEY and the installed CrewAI/LiteLLM stack:
python eval/run_eval.py --mode live
```

## Current project status

The backend core features are implemented. It provides authenticated identity, orders,
durable drafts, Firestore-backed attachments, controlled Intake/Policy/Resolution agents,
the stage-based `/chat` workflow, and idempotent automatic case creation. The frontend
provides the shared design system, public pages, customer support and My Cases,
a reviewer-only Review page, a legacy staff dashboard, and Firebase email/password,
email-link, and Google authentication. Mock
evaluation is available without an API key; live Groq evaluation
must be run separately with `LLM_MODE=live` and `GROQ_API_KEY` configured. See
`AI_USAGE.md` and `docs/qa-report.md` for implementation and verification notes.

## Limitations

- The demo focuses on damaged-product replacements for one fictional electronics store.
- Policy retrieval uses local lexical BM25 search rather than semantic embeddings.
- New attachments use Firestore chunks to survive backend restarts. This is a demo-scale solution; large-scale media should use dedicated object storage. Older local-file attachments remain dependent on their original files.
- Roman Urdu understanding depends on model quality and should be confirmed by the customer when critical fields are extracted.
- Live Groq usage is subject to shared token and rate limits; mock mode is provided for development and backup demonstrations.
- AccessDesk prepares requests and assists reviewers; it does not autonomously approve claims or issue payments.

## Hackathon pitch

AccessDesk shows a practical pattern for trustworthy agentic software: let specialized AI agents handle messy language, while deterministic services enforce identity, policy, consent, and data integrity. The result is faster support for small stores without handing business-critical decisions to the model.

---

Built for a Generative AI and Agentic AI hackathon. The complete product specification is maintained locally in `AccessDesk PRD.md`.
