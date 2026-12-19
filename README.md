# FinanceManager

Private, administrator-only loan and weekly collection management system.

**Status: All 8 stages complete.** Modules are being delivered incrementally;
placeholders in the UI are explicitly labelled with the stage that implements them.
No fake financial data or fake KYC results are generated anywhere.

---

## 1. Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js (App Router), React, TypeScript, Tailwind CSS, shadcn-style components, React Hook Form, Zod, TanStack Query, Recharts, next-intl |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL, Pytest |
| Security | Argon2id, AES-256-GCM envelope encryption, HttpOnly cookies, CSRF, strict CORS, rate limiting, audit logging |
| Operations | Docker, Docker Compose, environment-based configuration, encrypted private storage |

---

## 2. Repository layout

```
FinanceManager/
├── backend/
│   ├── app/
│   │   ├── main.py               FastAPI application
│   │   ├── core/                 config, database, security, encryption, errors
│   │   ├── models/               SQLAlchemy ORM models
│   │   ├── schemas/              Pydantic request/response schemas
│   │   ├── api/v1/               versioned REST routers
│   │   ├── services/             business logic (financial rules live here)
│   │   └── utils/                ID generation, validators
│   ├── migrations/               Alembic migrations
│   ├── tests/                    Pytest suites
│   ├── Dockerfile
│   ├── requirements.txt
│   └── pyproject.toml
├── frontend/
│   ├── src/app/                  App Router pages
│   ├── src/components/           UI, layout, feature components
│   ├── src/services/api.ts       single API client
│   ├── messages/{en,ta}.json     localization
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 3. Local development

### Prerequisites
Python 3.12, Node 20+, Docker with Compose v2, Git.

### Quick start (Docker)
```bash
cp .env.example .env
# Replace EVERY placeholder in .env, especially POSTGRES_PASSWORD,
# SECRET_KEY and DATA_ENCRYPTION_KEY.
docker compose up --build
```
- Frontend: http://localhost:3000
- Backend: http://localhost:8000
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/api/v1/health

Migration (`alembic upgrade head`) runs automatically in the backend container.
The backend image downloads and SHA-256 verifies the pinned YuNet and SFace models.
On a new database, open http://localhost:3000/register to create the first
administrator. Registration is disabled after that account is created.

### Running without Docker
```bash
python -m venv backend/.venv
backend/.venv/Scripts/activate        # Windows
# source backend/.venv/bin/activate   # macOS/Linux
pip install -r backend/requirements.txt

# start PostgreSQL yourself, then:
cd backend
python scripts/download_face_models.py
set DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/financemanager
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# separate terminal
cd frontend
npm install
npm run dev
```

### Tests
```bash
cd backend
.venv/Scripts/python -m pytest -q      # backend unit + API tests
.venv/Scripts/python -m ruff check app tests

cd frontend
npm run typecheck
npm test
```

---

## 4. Stage progress

| Stage | Scope | Status |
|---|---|---|
| 1 | Project foundation, Alembic, frontend scaffold, Docker, i18n skeleton | ✅ Complete |
| 2 | Admin authentication, sessions, CSRF, rate limiting, audit logging | ✅ Complete |
| 3 | Customers, KYC documents, camera capture, manual verification | ✅ Complete |
| 4 | Groups and membership history | ✅ Complete |
| 5 | Loan schemes, interest engine, loans, installments | ✅ Complete |
| 6 | Collection/allocation engine, transactions, ledger | ✅ Complete |
| 7 | Dashboard, reports, PDF/Excel, full en/ta translation | ✅ Complete |
| 8 | End-to-end tests, security review, backup/restore docs | ✅ Complete |

### Stage 1 details
- **Implemented:** FastAPI app with strict CORS, consistent error envelopes, health probe backed by a real DB query; Argon2id hashing; versioned AES-256-GCM encryption with context binding; SQLAlchemy 2.0 session management; Alembic initial migration for `admins` and `admin_sessions`; Next.js App Router scaffold with sidebar, language switcher, same-origin API rewrites, TanStack Query, shadcn-style primitives, English/Tamil message files; Docker Compose with PostgreSQL and persistent volumes.
- **Verification:** 11 backend tests pass (`pytest -q`); Alembic migration renders valid PostgreSQL DDL offline.
- **Not yet implemented:** all domain modules; placeholders are labelled and contain no fake data.

### Stage 2 details
- **Implemented:** Argon2id admin bootstrap CLI (`python -m app.cli create-admin`); opaque server-side sessions with SHA-256 token hashes in PostgreSQL; HttpOnly session cookie + readable CSRF cookie with header validation on every mutation; login rate limiting, DB lockout after repeated failures; password change with revocation of other sessions; append-only `audit_logs`; per-IP API rate limiter; protected frontend routes (middleware + `AuthGuard`), login form with React Hook Form + Zod, logout control and password-change screen; `npm audit` reports 0 vulnerabilities.
- **Verification:** 19 backend tests pass; backend Ruff clean; frontend typecheck, production build and 3 initial Vitest tests pass.
- **Not yet implemented:** customer/KYC/group/loan/collection modules.

### Stage 3 details
- **Implemented:** customer registration with atomic `CUS-00000n` IDs, search/filter/archive, duplicate-phone protection; encrypted private document/photo storage with magic-byte validation and authenticated previews (no public URLs, no storage refs in API responses); Aadhaar accepts only the last 4 digits; browser camera capture with explicit consent and retake/confirm flow; local CPU face comparison using OpenCV Zoo YuNet and SFace models, pinned to a repository revision and SHA-256 verified; explicit face-comparison consent; raw cosine score is advisory only and never auto-approves/rejects a customer; unsupported PDFs, missing faces, and ambiguous multi-face images return no score; it does not verify liveness or document authenticity; forced human review for every KYC decision; consent records, verification attempts and audit entries.
- **Model notices:** YuNet is MIT-licensed and SFace is Apache-2.0; their license texts are included beside the downloaded model files in the backend image. Comparison runs locally in the backend; face images are not sent to an external service. The model score is not calibrated as a KYC probability or validated for this application's population.
- **Verification:** 30 backend tests, 8 frontend tests, backend Ruff clean, frontend typecheck/build clean.
- **Not yet implemented:** groups, loans, collections, ledger, dashboard figures, reports.

### Stage 4 details
- **Implemented (backend):** `finance_groups` + `group_members` tables (Alembic migration `0004_groups`); atomic `GROUP-000n` IDs; group create/read/update + search; **capacity** enforcement (`capacity_min`/`capacity_max`, `group_full`, `invalid_capacity`, `group_inactive`); member add/remove with duplicate-active guard (`already_member`) and active-customer validation; **historical membership** — removal sets `is_active=false` + `left_at`, never deletes; `GET /groups/{id}/members?active_only=...`; `GET /groups/{id}/summary` (active + historical counts); `GET /customers/{id}/groups` (reverse lookup); audit entries for `group.created`/`group.updated`/`group.member_added`/`group.member_removed`; no fabricated loan/outstanding totals (`active_loan_count`/`outstanding_amount` stay `null`).
- **Implemented (frontend):** `/groups` list + search + create dialog (React Hook Form + Zod, `GroupForm`, `capacity_min/max` coerced to numbers); `/groups/[id]` detail (info card, summary, active/historical member toggle, add-member customer select filtered to active non-members, capacity-aware disable, member removal with explicit confirmation); `groupsApi`; complete `groups.*` translations in **en + ta**; nav entry reused.
- **Verification:** 34 backend tests (incl. `tests/test_groups.py`: sequence, invalid capacity, history preservation, capacity, customer reverse lookup), backend Ruff clean; frontend typecheck clean, 8 Vitest tests pass, production `next build` clean (`/groups`, `/groups/[id]`).
- **Not yet implemented:** loan linkage totals on groups, group-level financial aggregates (deferred to Stage 5/7), membership edit, `PATCH` capacity affecting existing over-limit membership reconciliation, group photo/documents.

### Creating the first administrator
```bash
cd backend
.venv/Scripts/python -m app.cli create-admin \
  --username admin --email admin@example.invalid \
  --password "<strong-password>"
```
The command refuses to run a second time. Passwords are never stored in plaintext.
For Docker, run it inside the backend container:
`docker compose exec backend python -m app.cli create-admin --username admin --email ...`

---

## 5. Business rules and configurable policies

These decisions affect financial correctness. They are documented here so they can be
confirmed or corrected. Most are implemented as configurable policies.

> **DECISION REQUIRED BEFORE PRODUCTION USE — interest basis.**
> The current `weekly_interest_rate` field means **percent per week**:
> `flat: interest = principal × rate% × weeks`. On that basis, 10% on ₹20,000 for
> 10 weeks produces ₹20,000 interest. The decision recorded in the project brief was
> **flat, annual** interest (`principal × rate% × weeks / 52`), which differs by ~52×.
> The engine has deliberately NOT been changed without confirmation, because doing so
> would alter financial results. Confirm the intended basis and then migrate the rate
> field/semantics (engine, schemas, migration, forms and tests) **before any real
> disbursement**.

1. **Interest methods:** flat and reducing-balance are supported and selected per
   scheme. Implemented default: flat, `interest = principal × rate × weeks / 100`
   (rate is per week — see the decision note above). Rounding: `NUMERIC(18,2)`; the
   final installment absorbs rounding residue so totals are exact.
2. **Payment allocation:** default policy is *oldest outstanding installment
   first*. Excess becomes a recorded advance balance. Policy will be configurable
   (`oldest_first`, `current_first`, `future_allocate`, `manual`).
3. **Advances:** kept as a separate liability and never counted as completed
   repayment. Auto-applied to upcoming installments only under an explicit policy.
4. **Late fees / interest on arrears:** none assumed. Confirm if the business charges them.
5. **Due dates:** calendar weekly from the disbursement date; no weekend/holiday shifting
   until a rule is supplied.
6. **Face matching:** no compliant licensed provider is configured. The system will
   expose a provider interface and a fully functional **manual** verification workflow;
   automated matching stays disabled and never produces invented scores.
7. **Aadhaar:** masked number only, encrypted at rest, no UIDAI integration claimed.
8. **Data retention:** document/photo retention period is not yet specified; a
   configurable retention job will be added once confirmed.
9. **Group loans:** individual loans associated with groups; no assumption of equal
   amounts or schedules across members.
10. **Currency precision:** paise (2 decimals) using Python `Decimal` and PostgreSQL
    `NUMERIC`; no floating-point arithmetic in financial paths.

---

## 6. Security notes

- No secret has a usable production default; production startup fails without
  `SECRET_KEY`, `DATA_ENCRYPTION_KEY` and non-wildcard CORS origins.
- Only password hashes are stored; plaintext passwords are never logged or returned.
- Identity documents/photos are encrypted before being written to a private,
  non-public storage path; access is through authenticated, audited endpoints only.
- `.env`, keys and private storage are git-ignored. Never commit credentials.
- HTTPS must be terminated at a reverse proxy in production; set `COOKIE_SECURE=true`.

---

### Stage 8 details
- **End-to-end test (`tests/test_e2e.py`):** one real flow bootstrap → login → customer → group+membership → scheme → group-linked loan → partial/late collection → ledger + customer/group aggregates → immutable waiver + payment reversal → persisted overdue → reports (JSON/PDF/XLSX) → dashboard → password change → logout; **audit trail** asserted; **empty DB has no fabricated figures**.
- **Security review (`tests/test_security_review.py`):** every protected GET returns 401 without session; every mutation returns `403 csrf_failed` without `X-CSRF-Token`; session tokens SHA-256 hashed & never returned; HttpOnly session + readable CSRF cookie; no password in auth responses/audit; validation errors **never echo submitted values**; full Aadhaar rejected, only `XXXX 1234` stored/shown, no storage refs; document content gated; **strict CORS** (`localhost:3000` allowed, evil origin denied); no plaintext passwords in audit.
- **Fixed during review:** `reversal` recomputed outstanding as `total - paid`, which silently erased prior adjustments; now unwound paid is **added back to existing outstanding** — caught by the E2E test. Test isolation: conftest force-sets secrets and clears global rate limiters per test.
- **Carryovers implemented:** immutable `adjustment`/`reversal` endpoints + audit; `POST /admin/refresh-overdue` persists `overdue` status; loan aggregates recomputed as **sum of installment outstanding** (fully transaction-based, reflects adjustments); `total_collected` subtracts reversals.
- **Verification:** backend **91 passed**, Ruff clean; frontend typecheck, 8 Vitest, `next build` clean; en/ta 346/346 key parity (valid JSON, no BOM/mojibake).
- **Honest remaining (optional, not claimed):** late-fee application, KYC-gated origination, group photos, final en/ta sweep of pre-existing hardcoded strings, multi-worker Redis rate limiting.

### Stage 7 details
- **Dashboard (`GET /dashboard?as_of=…`, `dashboard_service`)** … **all figures derived from real records, no fabrication:** customers total/active/archived/`kyc_verified`; groups total + active members; schemes total/active; loans active/closed + `total_principal`/`total_interest`/`total_payable`/`amount_paid`/`outstanding`/`advance_balance` (money 2-dp strings); collections `total_collected`(payments)/`total_advances`/`payment_count`/`transaction_count`; `overdue.count`+`amount` (`outstanding>0`, `due_date<as_of`, not waived); `as_of`. 
- **Aggregate population (no more `null`):** `CustomerSummary.active_loan_count`+`outstanding_amount`; `GroupSummary.active_loan_count`+`outstanding_amount`.
- **Reports (`report_service`, money strings, no floats):** `GET /reports/loan-portfolio`, `/reports/collections?start&end`, `/reports/overdue?as_of`, `/reports/customers/{id}/loans`, `format=json|pdf|excel`.
- **PDF/XLSX export (`export_service`, openpyxl + reportlab added to requirements):** real `application/pdf` (`%PDF`) + `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` (`PK`), `Content-Disposition` attachment; **no floats in cells** (defensive raise); title header; repeat table header.
- **Frontend:** real **Dashboard** (4 KPIs + loans/collections/overdue/customers/groups sections; empty `…`, honest loading/error) + **`/reports`** (loan portfolio / collections w/ period / overdue; JSON table; **Export Excel/PDF** links); `dashboardApi`, `reportsApi`, `types/reports.ts`; `reports.*` + dashboard `*Section`/`*Count`/etc en+ta.
- **i18n:** English + Tamil (`next-intl`, `NEXT_LOCALE`); my added namespaces (`groups`,`loanSchemes`,`loans`,`collections`,`transactions`,`reports`, dashboard additions) have **en/ta key parity** + valid JSON. (Pre-existing hardcoded English strings on some earlier pages are a known gap, not new fabricated data.)
- **Verification:** backend **80 passed** (+`test_dashboard_reports.py`: empty-zero, real figures, overdue, customer/group population, portfolio json/pdf/excel `%PDF`/`PK`, collections period + export, no-floats), **Ruff clean**; frontend typecheck, **8 Vitest**, `next build` clean (`/dashboard`,`/reports`); en/ta valid.
### Stage 6 details
- **Immutable ledger:** `transactions` (`TXN-000001…`, append-only; type `payment`/`advance`/`advance_applied`/`adjustment`/`reversal`; `customer_id`,`loan_id`,`group_id`,`amount NUMERIC(18,2)`,`payment_date`,`reference`,`notes`,`created_by`,`created_at`) + `allocations` (transaction→installment, amount; `RESTRICT`, no update/delete). Corrections = new `adjustment`/`reversal`, never mutation. Migration `0006_transactions` (after `0005`); also `loans.advance_balance NUMERIC(18,2)`.
- **Transaction-based balances:** installment `paid_amount`/`outstanding_amount` + `status`, loan `amount_paid`/`outstanding_amount`/`advance_balance`/`status`, are **recomputed from paid allocations**; `outstanding = total_payable - amount_paid` (floored 0); loan `active`→`closed` when `outstanding<=0`; money `Decimal`, no floats; money-as-strings.
- **Allocation engine (`app/services/allocation_engine.py`, pure Decimal):** snapshotted `loan.allocation_policy`; per-payment override. Concrete semantics (README §5 leaves `current_first`/`future_allocate` loose; documented here + tested):
  - `oldest_first` (default): **all** pending oldest first; **excess→advance**.
  - `current_first`: currently-due first, then oldest; excess→advance.
  - `future_allocate`: all pending oldest-first + **auto-apply advance to upcoming** (`advance_applied`).
  - `manual`: explicit `allocations`; can't over-allocate; no double/unknown ids; remainder→advance.
- **Collections** (`POST /loans/{id}/collections`, `CollectionCreate`): **partial**, **late** (pay anytime; `overdue` recomputed; **no late fee**), **advance**; amount `Decimal>0` finite; blocked on `cancelled`/`closed`. **Partial-pay** supported.
- **Advance:** separate liability; **not counted as completed repayment**; excess on payment → `advance_balance`; standalone `POST /loans/{id}/advance`; `POST /loans/{id}/apply-advance`; `future_allocate` auto-applies; applied reduces installments + `amount_paid`, clears advance. 
- **Overdue:** `GET /loans/{id}/overdue?as_of=…`. **Ledger:** `GET /loans/{id}/ledger`, `GET /customers/{customer_id}/ledger`, `GET …/advance`. **Audit** `collection.recorded`,`advance.recorded`. **Group aggregates** (`active_loan_count`,`outstanding_amount`) now computable (population deferred; still not fabricated).
- **Frontend:** `/collections` (loan select, payable/paid/outstanding, record payment [amount/date/notes], apply-advance, advance+policy, schedule, ledger); `/transactions` (immutable note + per-loan paid/outstanding/advance); `collectionsApi`, `types/transactions.ts`; `collections.*`/`transactions.*` en+ta; replace `ModulePlaceholder`.
- **Verification:** backend **71 passed** (+`test_allocation_engine.py`,`test_collections.py`: oldest/current/future/manual, excess→advance, partial, full→closed, late-no-fee, advance separate + apply, manual, immutability, ledger, invalid/closed, overdue), Ruff clean; Alembic `0005→0006` valid **PostgreSQL** DDL offline; frontend typecheck, **8 Vitest**, `next build` clean (`/collections`,`/transactions`); en/ta JSON valid.
- **Not yet implemented (Stage 7):** late-fee application, `overdue` persisted status, formal `adjustment`/`reversal` endpoints, group aggregates population, dashboard/reports.

### Stage 5 details
- **Interest engine (`app/services/interest_engine.py`, pure Decimal, no floats, no DB):**
  - `flat`: `total_interest = principal × rate/100 × weeks` (rate **per week**); principal and interest each spread equally across weeks.
  - `reducing_balance`: equal principal component + interest on **outstanding** balance each week; weekly payment varies. *(README §5 requires reducing-balance support but did not pin the exact amortization; equal-principal + reducing interest is the documented choice here.)*
  - Money `NUMERIC(18,2)`, `ROUND_HALF_UP`, **final installment absorbs rounding residue** so `Σprincipal=principal`, `Σinterest=total_interest`, `Σtotal=total_payable` exactly.
  - Due dates: calendar **weekly from disbursement** (`+7k` days), no weekend/holiday shifting.
- **Loan schemes** (`loan_schemes`, migration `0005_loans`, `SCHEME-000n`): `flat`/`reducing_balance`, `weekly_interest_rate`, `duration_weeks`, `min_amount`/`max_amount`, `allocation_policy` (`oldest_first`/`current_first`/`future_allocate`/`manual`, **applied in Stage 6**), `late_fee_enabled`/`late_fee_amount`/`grace_period_days` (**none assumed; recorded, not applied**), `status`, `description`; create/list/get/PATCH; audit; `SCHEME-0001…`.
- **Loans** (`loans`, `LOAN-000001…`, `NUMERIC(18,2)`): customer + optional `group_id` (**individual loans; no equal amounts/schedules assumed; customer must be active group member if a group is given**); scheme active check; `min/max` enforcement; **scheme terms snapshotted at origination** (later scheme edits don't rewrite history); `duration_weeks` override per loan; `total_interest`/`total_payable`, `amount_paid=0`, `outstanding=total_payable`; `disbursement_date`; `active`; list + filters (`customer_id`/`group_id`/`scheme_id`/`status`/search); `GET /loans/{id}/schedule`.
- **Installments** (`loan_installments`, unique `(loan_id, installment_number)`, `paid_amount=0`, `outstanding=total`, `pending`; `ON DELETE CASCADE`).
- **Money as strings** in API output (`"1000.00"`); inputs accept `Decimal` strings; **no floats anywhere**; reject non-finite.
- **KYC gating is NOT enforced in Stage 5** (documented); only customer `active` + group-membership + scheme-active + amount bounds. (Face-match still no scores; KYC manual from Stage 3.)
- **Frontend:** `/loan-schemes` (list + create/edit dialog + activate/deactivate; `LoanSchemeForm` RHF+Zod; no float math) and `/loans` (list + create `LoanForm` [customer/scheme/group selects; principal string; duration override]; schedule dialog); `loanSchemesApi`, `loansApi`, `types/loans.ts`, full `loanSchemes.*`/`loans.*` en+ta (parity verified); pages replace `ModulePlaceholder`.
- **Verification:** backend **56 passed** (+`test_interest_engine.py` pure Decimal incl. exact totals/residue/reducing/weekly dates/invalid; +`test_loans.py`: sequence, snapshot, bounds, inactive scheme, group membership, duration override, filters, money-as-string), Ruff clean, Alembic `0004→0005` renders valid **PostgreSQL** DDL offline; frontend typecheck clean, **8 Vitest**, `next build` clean (`/loan-schemes`, `/loans`).
- **Not yet implemented (Stage 6):** payments/collections, allocation engine (fields ready), advance handling, partial/late/advance, late-fee application, `overdue` recomputation, `amount_paid`/`outstanding` updates, `closed` status, transactions/ledger, group financial aggregates, KYC gating.

---

---

## 7. Backup, restore and operations

All state lives in two places: **PostgreSQL** (business records) and the encrypted
**private storage root** (documents/photos). **Never** commit or expose either.

### Backup
```bash
pg_dump -Fc -U financemanager -h localhost financemanager > backup/financemanager-DATE.dump
tar -czf backup/private-storage-DATE.tar.gz -C "$STORAGE_ROOT" .
```
`DATA_ENCRYPTION_KEY`, `SECRET_KEY`, `.env` and DB credentials are **not** part of the
backup archive; store them in a secret manager. Without the key, private files are
unrecoverable by design.

### Restore (destructive — test first on a copy)
```bash
# 1. stop the API so no writes occur
docker compose stop backend

# 2. restore the database into an EMPTY database
createdb -U financemanager financemanager_restore
pg_restore -Fc -U financemanager -d financemanager_restore backup/financemanager-DATE.dump
# verify, then swap names / DATABASE_URL, then re-run: alembic upgrade head

# 3. restore private storage (same key as at backup time!)
mkdir -p "$STORAGE_ROOT" && tar -xzf backup/private-storage-DATE.tar.gz -C "$STORAGE_ROOT"

# 4. restart and verify
docker compose start backend
curl -fsS http://localhost:8000/api/v1/health
```
Restoring **must** use the same `DATA_ENCRYPTION_KEY` used at backup time; a different
key makes every document/photo undecryptable. Verify a KYC document preview after restore.

### Retention & rotation
- Document/photo retention period is **not specified** by the business; no automatic
  deletion is performed. Define and configure a retention job before production.
- Rotate `SECRET_KEY` (invalidates all sessions) and `DATA_ENCRYPTION_KEY` (requires
  re-encryption of private files) only with a documented migration window.
- Backups should be encrypted at rest, access-logged, and periodically restore-tested.

---

---

## 8. Free internet deployment (Oracle Always Free + Cloudflare Tunnel)

**Recommended no-monthly-cost setup:** one Oracle Cloud **Always Free Ampere (ARM)** VM
runs *all three* services via `docker-compose.prod.yml`, with persistent Docker volumes
for PostgreSQL and encrypted KYC files. **Cloudflare Tunnel** provides HTTPS and a public
hostname with **no inbound ports** on the VM. The browser calls the frontend's own domain;
Next.js proxies `/api/v1` server-side to the backend, so session cookies stay same-site.

- Cost: **₹0/month within vendor free tiers**. Oracle signup requires a card but charges
  nothing while you stay inside **Always Free** limits — **verify current terms** before
  committing (free tiers change). **A domain on Cloudflare is required for a stable HTTPS hostname** — domains usually cost a small amount per year, so “no monthly cost” assumes you already own one. For a throwaway test you can use a temporary `trycloudflare.com` URL instead (it changes on restart).
- Security: database/backend ports are **not published**; only Cloudflare reaches the VM.
  Use exact `CORS_ORIGINS` (never `*`), `COOKIE_SECURE=true`, strong generated secrets.

### 1. VM (once)
Sign up → *Create an Ampere A1 instance* (Ubuntu 24.04 ARM) in an Always Free region.
Attach a public IPv4 (needed to pull images; tunnel needs **no** incoming ports).
Restrict SSH ingress to your own IP only.

### 2. Install + get the code
```bash
ssh ubuntu@<vm-ip>
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER && newgrp docker
sudo apt install -y git
git clone <your-private-repo-url> ~/FinanceManager   # or upload the folder
cd ~/FinanceManager
```

### 3. Secrets (on the VM, never in Git)
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"          # SECRET_KEY
python3 -c "import os,base64; print(base64.b64encode(os.urandom(32)).decode())"  # DATA_ENCRYPTION_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(32))"          # POSTGRES_PASSWORD
cp .env.production.example .env
chmod 600 .env
nano .env
```
Set: the same strong password in `POSTGRES_PASSWORD` **and** `DATABASE_URL`,
`SECRET_KEY`, `DATA_ENCRYPTION_KEY` (exact base64 of 32 bytes),
`CORS_ORIGINS=https://finance.example.com` (your exact hostname),
`COOKIE_SECURE=true`, and `CLOUDFLARE_TUNNEL_TOKEN` from step 4.

**Back up `DATA_ENCRYPTION_KEY` separately.** Losing it makes every stored document
and photo permanently unreadable by design.

### 4. Cloudflare Tunnel (free HTTPS)
Add your domain to Cloudflare (free plan) → **Zero Trust → Networks →
Tunnels → Create a tunnel → Docker** → copy the token into `.env`. Add a **Public
Hostname**: `finance.example.com` → Service **HTTP** `frontend:3000`.

### 5. Start
```bash
docker compose -f docker-compose.prod.yml --profile tunnel up -d --build
docker compose -f docker-compose.prod.yml ps
```
The frontend image bakes `BACKEND_URL=http://backend:8000` into its server-side rewrite;
the browser never talks to the backend directly.

### 6. Create the single administrator (once)
```bash
docker compose -f docker-compose.prod.yml exec backend \
  python -m app.cli create-admin --username admin \
  --email admin@example.invalid --password '<strong-password>'
```
The CLI refuses to run twice. Then visit `https://finance.example.com/login`.
Health probe: `curl -fsS https://finance.example.com/api/v1/health`.

### 7. Backup / restore / updates
Use §7 with the production service names:
```bash
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U financemanager financemanager > backup/db-\$(date +%F).dump
docker run --rm -v financemanager_private-storage:/data -v "\$PWD/backup:/backup" \
  alpine tar -czf /backup/private-\$(date +%F).tar.gz -C /data .
# update
git pull && docker compose -f docker-compose.prod.yml --profile tunnel up -d --build
```
**Never change `DATA_ENCRYPTION_KEY`** after documents exist (rotation needs a
re-encryption migration). Restore with the exact key used at backup time.

### Demo-ready live link (for a customer walkthrough)
After step 6 above, seed clearly-labelled **synthetic** records (real Decimal-calculated
figures, **no invented KYC scores**) so the customer sees a populated app:

```bash
docker compose -f docker-compose.prod.yml exec -e DEMO_ADMIN_PASSWORD='<strong-demo-password>' \
  backend python -m scripts.seed_demo
```
The command prints the demo username/password once. Records are prefixed `DEMO` and
noted `SYNTHETIC DEMO RECORD — not a real customer`; delete them (or recreate the VM)
after the presentation. **Never reuse the demo password in production.**

Suggested 5-minute walkthrough:
1. Login at `https://<your-domain>/login` with the demo credentials.
2. **Dashboard** — totals are computed from PostgreSQL, not hardcoded.
3. **Customers → DEMO Customer A** — profile, KYC status `not started` (no fake score).
4. **Groups → DEMO Weekly Group** — membership + group loan totals.
5. **Loan schemes → DEMO Flat 1%/week** — flat method, 1%/week, `oldest_first`.
6. **Loans → DEMO loan** — principal ₹10,000, 10 weekly instalments, interest/EMI from the real engine; open **Schedule**.
7. **Collections** — record a small payment; watch instalment/loan balances recalculate.
8. **Ledger** — immutable payment records; **Reports** — portfolio + PDF/Excel export.
9. Explain business rules in §5 (allocation policy, advances, no late fees, manual KYC).

**Honest caveat:** a browser-temporary tunnel from a developer machine is not a reliable
customer link — tunnels are blocked here and die with the process. Use your own always-on
Oracle VM for the live URL.

### 8. Operational cautions
- "Free" = within vendor limits; Keep the VM active and monitor Oracle usage alerts.
- Do **not** publish ports 3000/8000/5432; reach the app only through the tunnel.
- In-memory rate limiting is fine for this **single-worker** VM; swap to Redis if you
  ever scale to multiple workers.
- This is financial data: test the restore drill, restrict who has SSH and the admin
  password, and keep the VM patched.

---

## 9. Remaining tasks

All 8 stages are functionally complete and verified. **Blocking before real use:**
confirm the interest-basis decision in §5. Optional future work: late-fee application,
KYC-gated origination, group photos, final en/ta sweep of pre-existing hardcoded
strings, Redis-backed multi-worker rate limiting, automated restore drills.
