# Fair Claim — Indian Health Insurance Policy X-Ray & Claim Auditor

Full-stack MVP inside a single monorepo for decoding Indian health insurance clauses, simulating pre-admission room-rent deductions, deterministically auditing hospital bills under IRDAI rules, and generating multilingual (`EN` / `HI` / `MR`) GRO dispute kits.

## Non-Negotiable Guardrails
1. **Deterministic Finance Math**: Every rupee total, deduction ratio, moratorium flag, PED cap check, and flat-tariff recalculation lives in pure Python (`backend/irdai_rule_engine.py`) using `decimal.Decimal` (`ROUND_HALF_UP`). LLMs never compute or mutate rupee amounts.
2. **PII Redaction First**: `backend/ai/pii_redactor.py` strips names, Indian phone numbers, PAN, Aadhaar, policy/member IDs, and personal emails locally before sending text to Gemini.
3. **Contract Lock**: `contracts/irdai_rules.json`, `contracts/api_examples.json`, and `backend/schemas.py` are the single source of truth.
4. **Rate-Limit Resilience**: SHA-256 caching via Firestore (`backend/firestore_client.py` with in-memory fallback locally), exponential backoff on HTTP 429, automatic fallback from `gemini-4-hydrogen` → `gemini-3.8-flash`, and `?mock=true` frontend mode.
5. **Security Hygiene**: Zero hardcoded keys; `.env` and service-account JSONs are gitignored and dockerignored.

## Monorepo Structure
```text
├── contracts/
│   ├── api_examples.json       # Locked request/response fixtures & mock fallback
│   └── irdai_rules.json        # June 2020 & May 29, 2024 IRDAI rules + GRO directory
├── backend/
│   ├── main.py                 # FastAPI app (CORS, /health, /api/v1/*)
│   ├── schemas.py              # Canonical Pydantic v2 schemas
│   ├── irdai_rule_engine.py    # Deterministic Decimal math engine
│   ├── firestore_client.py     # SHA-256 Firestore cache + Razorpay IFSC lookup
│   ├── ai/
│   │   ├── pii_redactor.py     # Local regex PII redaction
│   │   ├── gemini_extractor.py # google-genai Interactions API + backoff/fallback
│   │   └── dispute_drafter.py  # EN/HI/MR GRO appeal kit + math-integrity lock
│   ├── tests/
│   │   └── test_rule_engine.py # Verifies ₹88,889 & ₹1,42,222 + PII + API tests
│   ├── Dockerfile              # Cloud Run container (python:3.12-slim)
│   └── requirements.txt
├── frontend/                   # Next.js 15 + Tailwind + Recharts workbench
└── demo-fixtures/
    ├── policies/               # JSON + selectable PDF policy fixtures (with synthetic PII)
    ├── bills/                  # Anonymized ₹3.65L cardiac bill & scenario expectations
    └── pitch/                  # 3-slide outline & 3-minute live demo script
```

## Quick Start (Local)

### Backend (FastAPI + Pytest)
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
backend\.venv\Scripts\pytest.exe -v backend\tests\test_rule_engine.py
backend\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --reload --port 8000
```

### Frontend (Next.js 15)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
- Live mode: `http://localhost:3000`
- Offline demo fallback: `http://localhost:3000/?mock=true`

## Environment Variables
| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(optional locally)* | Enables live Gemini Interactions API extraction & drafting |
| `GEMINI_PRIMARY_MODEL` | `gemini-4-hydrogen` | Primary structured-output model |
| `GEMINI_FALLBACK_MODEL` | `gemini-3.8-flash` | Automatic fallback on HTTP 429 / quota errors |
| `FIRESTORE_ENABLED` | `false` | Set `true` in Cloud Run to cache by SHA-256 in Firestore |
| `GCP_PROJECT_ID` | *(ADC default)* | GCP project for Firestore |
| `ALLOWED_ORIGINS` | `http://localhost:3000` | Comma-separated frontend origins for CORS |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Backend Cloud Run URL for Next.js frontend |

## Live Deployment (GitHub Pages + Optional Cloud Run)
Every push to `main` runs `.github/workflows/deploy-pages.yml`:
1. Runs `pytest -v backend/tests/test_rule_engine.py` on Python 3.12.
2. Builds a static Next.js export (`frontend/out`) and publishes it to GitHub Pages.

- **Team URL:** https://adityajd-skq.github.io/FairClaim/
- **One-time GitHub setup:** Go to **Settings → Pages → Build and deployment → Source** and select **GitHub Actions**.
- **Automatic Demo Mode:** On `*.github.io`, the app runs in deterministic Demo Mode by default (all 3 sample policies, Room-Rent Simulator, editable ₹3.65L Bill Audit Table with ₹88,889 → ₹1,42,222 Flat-Tariff toggle, and `EN`/`HI`/`MR` GRO Dispute Kit work with zero backend errors).
- **Optional Cloud Run Hook:** Once your FastAPI backend is deployed below, add the repository variable `NEXT_PUBLIC_API_BASE_URL` (under **Settings → Secrets and variables → Actions → Variables**) set to your Cloud Run URL, include `ALLOWED_ORIGINS=https://adityajd-skq.github.io` on Cloud Run, and re-run the workflow.

## Cloud Run Deployment (Manual)
```bash
# Build from repository root
docker build -f backend/Dockerfile -t gcr.io/<PROJECT_ID>/fair-claim-backend .

# Push & deploy to Cloud Run (enable Secret Manager for GEMINI_API_KEY)
gcloud builds submit --tag gcr.io/<PROJECT_ID>/fair-claim-backend .
gcloud run deploy fair-claim-backend \
  --image gcr.io/<PROJECT_ID>/fair-claim-backend \
  --region asia-south1 \
  --allow-unauthenticated \
  --set-env-vars "FIRESTORE_ENABLED=true,GCP_PROJECT_ID=<PROJECT_ID>,ALLOWED_ORIGINS=https://<YOUR_FRONTEND_URL>" \
  --set-secrets "GEMINI_API_KEY=gemini-api-key:latest"
```
