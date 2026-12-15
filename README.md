# TestPilot AI

An AI-powered QA & Test Automation Platform for generating test cases from requirements (PDF, DOCX, Excel, text) and OpenAPI specs, exporting styled Excel test suites, and generating & executing TypeScript `@playwright/test` scripts in an isolated server runner.

---

## Architecture

```
Anti-Game-PJ/
├── backend/                     # FastAPI (Python 3.12+) + Node.js 22 & Playwright Chromium
│   ├── app/
│   │   ├── api/v1/              # REST endpoints (/projects, /ai-configs, /requirements, /api-specs, /test-cases, /automation, /exports, /reports)
│   │   ├── core/                # Config, Fernet BYOK encryption, Supabase JWT auth & repository
│   │   ├── models/              # Pydantic v2 schemas
│   │   └── services/
│   │       ├── automation/      # TypeScript @playwright/test generator & subprocess runner
│   │       ├── exporter/        # Styled .xlsx exporter (openpyxl)
│   │       ├── llm/             # BYOK LLM clients (Gemini, OpenAI, Custom OpenAI-compatible)
│   │       └── parsers/         # PDF, DOCX, Excel, and OpenAPI 3.x / Swagger 2.0 parsers
│   ├── tests/                   # Pytest unit & integration tests
│   └── Dockerfile
├── frontend/                    # Next.js (App Router, TypeScript, Tailwind CSS)
│   ├── src/
│   │   ├── app/                 # Dashboard, Login, AI Settings, Projects, Requirements, Test Cases, API Testing, Automation
│   │   └── lib/                 # Supabase client, TypeScript types, typed API client
│   └── Dockerfile
├── supabase/
│   └── migrations/
│       └── 001_initial_schema.sql
├── docker-compose.yml
├── .env.example
└── .gitignore
```

### Core Capabilities

- **Bring Your Own Key (BYOK) AI Providers**: Configure Gemini, OpenAI, or any OpenAI-compatible custom endpoint (`base_url`). API keys are encrypted at rest with Fernet (`ENCRYPTION_KEY`).
- **Requirements Ingestion**: Upload PDF (`pdfplumber`), DOCX (`python-docx`), or Excel (`pandas`/`openpyxl`) documents, preview extracted text, and generate structured test cases.
- **API Testing**: Import OpenAPI 3.x / Swagger 2.0 (JSON/YAML) or define manual endpoints, then generate API test cases and Playwright API tests.
- **Test Case Management & Excel Export**: Create detailed manual test cases with descriptions, preconditions, tags, and structured action/data/expected steps; filter, inline-edit, update status/priority, and export formatted `.xlsx` test suites.
- **Playwright TypeScript Automation**: Generate `@playwright/test` `.spec.ts` files, download them, or run them directly on the backend in an isolated temporary directory with Chromium and capture logs + failure screenshots.

---

## Prerequisites

- **Python**: 3.12+
- **Node.js**: 22+ (with `npm` and `npx`)
- **Docker & Docker Compose** (optional, for containerized setup)
- **Supabase** project (optional for local dev/testing; backend supports in-memory/dev-mode fallback when Supabase env vars are not set)

---

## Setup

### 1. Environment Variables

Copy `.env.example` to `.env` at the repository root and fill in your values:

```bash
cp .env.example .env
```

Generate a Fernet `ENCRYPTION_KEY`:

```bash
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 2. Supabase Database Migration

Apply `supabase/migrations/001_initial_schema.sql` to your Supabase project via the Supabase SQL Editor or Supabase CLI:

```bash
supabase db push
```

The migration creates the following tables with UUID primary keys, foreign keys, indexes, `updated_at` triggers, and Row Level Security (RLS) policies:
- `projects`
- `ai_provider_configs`
- `requirements`
- `api_specs`
- `test_cases`
- `automation_scripts`
- `test_runs`
- `export_logs`

---

## Local Development

### Backend (FastAPI + Playwright)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Install Playwright test runner and Chromium browser (for server-side execution)
npm install -g @playwright/test
npx playwright install chromium

# Start the API server on http://localhost:8000
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run backend tests:

```bash
cd backend
pytest -v
```

### Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

The frontend runs on [http://localhost:3000](http://localhost:3000).

Type-check and build frontend:

```bash
cd frontend
npx tsc --noEmit
npm run build
```

---

## Docker

Run both services (`backend` on port `8000` with Python + Node + Playwright Chromium, and `frontend` on port `3000`) with Docker Compose:

```bash
docker compose up --build
```

Services:
- **Backend API & Swagger Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Backend Health Check**: [http://localhost:8000/health](http://localhost:8000/health)
- **Frontend UI**: [http://localhost:3000](http://localhost:3000)
