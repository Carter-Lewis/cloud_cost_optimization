# Cloud Cost Optimization — Architecture Plan

## Context

Greenfield SaaS application that reads AWS billing/usage data via the Cost Explorer API, identifies optimization opportunities, and surfaces them through both a Django web UI and a pip-installable CLI tool. The backend is a single Django REST Framework API consumed by both interfaces. The architecture is designed from day one to be multi-tenant, extensible to other cloud providers (GCP, Azure), and ready for Stripe monetization without structural changes.

---

## Tech Stack

| Layer | Choice | Reason |
|---|---|---|
| Web framework | Django 5.1 + DRF 3.15 | Django for web UI + admin; DRF for the shared REST API |
| Auth | djangorestframework-simplejwt 5.3 | JWT for CLI; session auth for web UI |
| Database | PostgreSQL 16 via psycopg3 | JSONB for raw cost data, UUID PKs, proper multi-tenancy |
| Task queue | Celery 5.4 + Redis 7 | Async AWS polling, scheduled syncs, recommendation generation |
| AWS SDK | boto3 1.34 | Cost Explorer, STS AssumeRole, CloudWatch |
| Encryption | cryptography 42 (Fernet) | Double-layer credential encryption (app + pgcrypto) |
| Frontend | Django templates + HTMX 1.9 + Alpine.js 3 + Tailwind CSS 3 | No JS build step; reactive UI via HTMX partials |
| Charts | Chart.js 4 | Cost trend visualization |
| CLI framework | Typer 0.12 + rich 13 + httpx 0.27 | Type-annotated commands, OS keyring auth, pretty tables |
| Dev tooling | uv, ruff, mypy, pytest, moto, pre-commit, detect-secrets | Fast deps, unified linting, AWS mocking |

---

## Repository Structure

```
cloud_cost_optimization/
├── .github/workflows/          # ci.yml, deploy-staging.yml, deploy-prod.yml
├── .pre-commit-config.yaml
├── .env.example
├── docker-compose.yml          # db, redis, web, worker, beat, flower, tailwind
├── docker-compose.prod.yml
├── Dockerfile                  # Django + gunicorn
├── Dockerfile.worker           # Celery worker (separate for scaling)
├── pyproject.toml              # All deps + ruff, mypy, pytest config
├── uv.lock
├── manage.py
│
├── config/                     # Django project settings
│   ├── settings/
│   │   ├── base.py
│   │   ├── development.py
│   │   ├── production.py
│   │   └── test.py
│   ├── urls.py
│   ├── celery.py
│   └── asgi.py / wsgi.py
│
├── apps/
│   ├── core/                   # Base models, middleware, shared utilities
│   ├── accounts/               # User, Organization, Membership, APIKey
│   ├── cloud_accounts/         # CloudAccount, AWSAccount, credential vault
│   ├── cost_data/              # CostSnapshot, DailyCost, MonthlySummary, BudgetAlert
│   ├── recommendations/        # Recommendation model + rule registry + built-in rules
│   ├── jobs/                   # Celery tasks, JobRun audit log
│   └── billing/                # Subscription, Plan stubs (Stripe-ready)
│
├── api/
│   ├── urls.py                 # Aggregates v1 router
│   └── v1/
│       ├── auth/               # JWT + API key endpoints
│       ├── accounts/           # Org + user management
│       ├── cloud_accounts/     # AWS account CRUD + credential endpoints
│       ├── cost_data/          # Cost query endpoints
│       ├── recommendations/    # Recommendations CRUD
│       └── billing/            # Stripe checkout/portal/webhooks (stubbed)
│
├── frontend/
│   ├── templates/              # base.html, dashboard/, costs/, recommendations/
│   ├── static/js/ static/css/
│   └── theme/                  # django-tailwind theme app
│
├── cli/
│   ├── pyproject.toml          # Separate; published as `cloudcost-cli` on PyPI
│   └── cloudcost/
│       ├── main.py             # Typer entrypoint
│       ├── auth.py             # API key + keyring integration
│       ├── client.py           # httpx API client wrapper
│       └── commands/           # configure, accounts, costs, recommend, billing
│
├── docs/
└── scripts/
    ├── bootstrap_dev.sh
    └── seed_data.py
```

---

## Django Apps

### `apps/core`
- Abstract base models: `UUIDPrimaryKeyModel`, `TimeStampedModel` (all models inherit these)
- Tenant-context middleware (injects org from JWT claim into thread-local)
- Request-ID injection middleware
- Uniform JSON response envelope: `{"data": ..., "meta": ..., "errors": []}`
- `encrypt_field` / `decrypt_field` utilities
- Custom management commands: `create_org`, `rotate_keys`

### `apps/accounts`
- `User` model (email-based, no username field)
- `Organization` (tenant unit; slug is URL identifier)
- `Membership` (User ↔ Organization M2M with roles: `owner`, `admin`, `member`, `readonly`)
- `APIKey` (prefix + SHA-256 hash; full key shown once at creation, never stored plaintext)
- Email invitation flow
- Django views for login/register/logout (web UI)

### `apps/cloud_accounts`
- `CloudProvider` enum: `aws` | `gcp` | `azure` (extensibility anchor)
- `CloudAccount` base model with `provider` discriminator
- `AWSAccount` (OneToOne → CloudAccount): stores Fernet-encrypted credentials blob
- `CredentialService`: unified interface for get_boto3_session(), encrypt(), decrypt()
- Two credential methods: `iam_keys` (access key + secret) or `role_arn` (STS AssumeRole, preferred)
- STS session tokens cached in Redis (50-min TTL, tokens last 60 min)
- Credential validation task (triggered on save)

### `apps/cost_data`
- `CostSnapshot` — one polling run (stores raw Cost Explorer JSON response as JSONB)
- `DailyCost` — normalized per (account, date, service, region) with upsert support
- `MonthlySummary` — pre-aggregated for fast dashboard loads
- `BudgetAlert` — user-defined spend thresholds
- `CostQueryService` — all queryset logic lives here; API layer delegates to it

### `apps/recommendations`
- `Recommendation` model (rule_id, resource_id, severity, estimated_savings, evidence JSONB, status)
- `RuleRegistry` — class-based plugin registry; rules are activated via `@rule` decorator
- Built-in rules: `UnderutilizedEC2`, `IdleRDS`, `UnattachedEBS`, `OldSnapshots`, `S3IntelligentTiering`, `ReservedInstanceCoverage`
- `RecommendationService` — orchestrates running all registered rules against an account

### `apps/jobs`
- All Celery task definitions (thin wrappers that delegate to service classes)
- `JobRun` audit log (task name, org, account, status, error message, timing)
- Periodic schedule stored in database via `django-celery-beat`
- Key tasks: `poll_aws_costs`, `generate_recommendations`, `validate_aws_credentials`, `send_budget_alerts`
- Default schedule: every 6 hours per account (free tier: 24 hours)

### `apps/billing`
- `Plan` model (name, limits, `stripe_price_id` nullable)
- `Subscription` model (status, `stripe_customer_id`, `stripe_subscription_id`, period dates)
- `check_quota()` service — already called by account creation and user invitation from day one
- Stubbed webhook handler (returns 200, logs events; fully implemented when Stripe is activated)

---

## API Design (v1)

All endpoints under `/api/v1/`. Standard response envelope: `{"data": ..., "meta": ..., "errors": []}`.

### Auth
```
POST /api/v1/auth/token/                  # Email + password → JWT pair
POST /api/v1/auth/token/refresh/          # Refresh token → new access token
POST /api/v1/auth/api-keys/               # Create CLI API key (key shown once)
GET  /api/v1/auth/api-keys/               # List keys (prefix only, no secrets)
DEL  /api/v1/auth/api-keys/{id}/
```

### Orgs & Members
```
GET/POST /api/v1/orgs/
GET/PATCH /api/v1/orgs/{slug}/
GET  /api/v1/orgs/{slug}/members/
POST /api/v1/orgs/{slug}/members/invite/  # { email, role }
PATCH/DEL /api/v1/orgs/{slug}/members/{user_id}/
```

### Cloud Accounts
```
GET/POST /api/v1/orgs/{slug}/cloud-accounts/
  # POST body: { name, provider, credential_method, aws_account_id, credentials: {...} }
  # Credentials NEVER returned in responses
GET/PATCH/DEL /api/v1/orgs/{slug}/cloud-accounts/{id}/
POST /api/v1/orgs/{slug}/cloud-accounts/{id}/validate/  → { job_id }
POST /api/v1/orgs/{slug}/cloud-accounts/{id}/sync/      → { job_id }
```

### Cost Data
```
GET /api/v1/orgs/{slug}/costs/summary/    # ?start=&end=&account_id=
GET /api/v1/orgs/{slug}/costs/daily/      # ?start=&end=&service=&region=&granularity=
GET /api/v1/orgs/{slug}/costs/snapshots/
```

### Recommendations
```
GET /api/v1/orgs/{slug}/recommendations/           # ?status=&severity=&account_id=
GET /api/v1/orgs/{slug}/recommendations/{id}/
POST /api/v1/orgs/{slug}/recommendations/{id}/dismiss/   # { reason }
POST /api/v1/orgs/{slug}/recommendations/{id}/resolve/
```

### Jobs
```
GET /api/v1/orgs/{slug}/jobs/
GET /api/v1/orgs/{slug}/jobs/{id}/        # Polling endpoint for CLI
```

### Billing (stubbed)
```
GET  /api/v1/billing/subscription/
GET  /api/v1/billing/plans/
POST /api/v1/billing/checkout/            # → Stripe Checkout session
POST /api/v1/billing/portal/              # → Stripe customer portal
POST /api/v1/billing/webhooks/            # Stripe webhook receiver
```

---

## Key Data Models

### `accounts`
- `User`: id (UUID), email (unique), full_name, is_active, is_staff
- `Organization`: id, name, slug (unique), created_by FK
- `Membership`: user FK, organization FK, role, UNIQUE(user, org)
- `APIKey`: prefix (8 chars), hashed_key (SHA-256), last_used, expires_at, is_active

### `cloud_accounts`
- `CloudAccount`: organization FK, name, provider, status, last_validated, last_synced
- `AWSAccount` (OneToOne → CloudAccount): aws_account_id (12-digit), credential_method, encrypted_credentials (BinaryField, Fernet-encrypted JSON)

### `cost_data`
- `CostSnapshot`: cloud_account FK, period_start/end, granularity, status, raw_response (JSONField), polled_at
- `DailyCost`: snapshot FK, cloud_account FK, date, service, region, amount (Decimal), is_estimated; INDEX(account, date), INDEX(account, service, date)
- `MonthlySummary`: cloud_account FK, year, month, total_amount, by_service/by_region (JSONField), UNIQUE(account, year, month)
- `BudgetAlert`: org FK, cloud_account FK (null=all), threshold_amount, threshold_pct_change, notification_email

### `recommendations`
- `Recommendation`: cloud_account FK, rule_id, resource_id, resource_type, title, description, severity, estimated_monthly_savings, evidence (JSONField), status, dismissed_by FK, UNIQUE(account, rule_id, resource_id) where status=open

### `jobs`
- `JobRun`: celery_task_id, task_name, org FK, cloud_account FK, status, started_at, finished_at, error_message, metadata (JSONField)

### `billing`
- `Plan`: name, max_accounts, max_users, monthly_price_cents, stripe_price_id
- `Subscription`: organization (OneToOne), plan FK, status, stripe_customer_id, stripe_subscription_id, current_period_end

---

## AWS Integration Architecture

### Credential Flow
1. User submits credentials via API → `CredentialService.encrypt()` → stored as Fernet-encrypted blob
2. On any AWS call → `CredentialService.get_boto3_session(account)` decrypts blob, creates session
3. For `role_arn`: calls `sts:AssumeRole`, caches token in Redis (50-min TTL)
4. For `iam_keys`: creates session directly from decrypted key pair

### Cost Explorer Polling
1. `poll_aws_costs(account_id)` task creates `JobRun` + `CostSnapshot`
2. Calls `ce.get_cost_and_usage()` (DAILY granularity, last 90 days, grouped by SERVICE + REGION)
3. Bulk-upserts `DailyCost` rows; updates `MonthlySummary` via aggregation query
4. Enqueues `generate_recommendations(account_id)` as downstream task
5. Updates `JobRun.status` on success/failure; retries 3x with exponential backoff

---

## CLI Design

### Auth Flow
1. `cloudcost configure` prompts for API URL + email + password
2. Exchanges for JWT → immediately creates a permanent API key via `POST /api/v1/auth/api-keys/`
3. Stores API key in OS keyring (macOS Keychain / Windows Credential Manager / Linux Secret Service)
4. Config file at `~/.cloudcost/config.toml` stores: api_url, default_org, output_format

### Authentication Header
`Authorization: ApiKey {key}` — server looks up by prefix (first 8 chars), compares SHA-256 hash

### Key Commands
```bash
cloudcost configure
cloudcost accounts list / add / remove / sync <id>
cloudcost costs summary [--start] [--end]
cloudcost costs breakdown --by service|region [--format json|csv|table]
cloudcost recommend list [--severity] [--format]
cloudcost recommend show <id>
cloudcost recommend dismiss <id> [--reason]
cloudcost jobs list / status <id>
```

---

## Security Architecture

- **Credential encryption**: Fernet (app-layer) + pgcrypto (DB-layer). Key sourced from `CREDENTIAL_ENCRYPTION_KEY` env var, never stored in DB. `rotate_credentials_key` management command for key rotation.
- **API key hashing**: Format `cc_{prefix8}_{random56}`. SHA-256 stored; full key shown once, never stored.
- **Password hashing**: Argon2id via argon2-cffi.
- **DRF permission classes**: `IsOrgMember`, `IsOrgAdmin`, `IsOrgOwner` — stacked on each viewset.
- **Tenant isolation**: Every `get_queryset()` filters by org from URL; no row-level security that could be forgotten — explicit ORM filter is the only gate.
- **Rate limiting**: 100 req/min authenticated, 10 req/min for `/auth/token/`.
- **Secrets**: All injected via env vars; `.env.example` documents all required keys; `detect-secrets` pre-commit hook blocks commits with credentials.
- **HTTPS**: `SECURE_SSL_REDIRECT=True` + HSTS in production.

---

## Extension Points

### Adding GCP / Azure
1. Add value to `CloudProvider` enum
2. Create `GCPAccount` / `AzureAccount` model (OneToOne → CloudAccount)
3. Create provider-specific `CredentialService` subclass
4. Create provider-specific poller in `apps/cost_data/services/`
5. `PollerFactory` maps `provider` string → poller class
6. All API endpoints, `CostSnapshot`/`DailyCost`/`Recommendation` models unchanged

### Adding Stripe
1. `apps/billing` models + quota hooks already in place
2. Implement checkout + portal endpoints in `api/v1/billing/`
3. Implement webhook handler to update `Subscription.status`
4. No changes to other apps needed

### Adding Recommendation Rules
```python
@rule("aws.ec2.my_check", severity="high")
class MyRule:
    def check(self, account, cost_snapshot) -> list[RecommendationResult]: ...
```
Register in `apps/recommendations/rules/__init__.py`. No other changes.

### API Versioning
Add `api/v2/` alongside `api/v1/`. V2 serializers/viewsets inherit from V1 and override what changes. Service classes and models shared across versions.

---

## Implementation Sequence

| Phase | Scope |
|---|---|
| 1 | Django skeleton, Docker Compose, base models, accounts app, JWT auth, CI green |
| 2 | `cloud_accounts` app, credential encryption, boto3 session factory, validation task |
| 3 | `cost_data` + `jobs` apps, Cost Explorer poller, cost summary API endpoint |
| 4 | `recommendations` app, rule registry, first 3 rules (EC2, RDS, EBS) |
| 5 | Django web frontend — dashboard, cost charts, recommendations list |
| 6 | CLI package, configure wizard, costs + recommend commands, PyPI packaging |
| 7 | `billing` stubs, quota enforcement, rate limiting, security hardening |
| 8+ | Full Stripe integration, additional cloud providers |

---

## Verification

Each phase is testable:
- Phase 1: `pytest` green, `docker compose up` starts clean, login via Django admin
- Phase 2: `cloudcost accounts add` connects a real AWS account; `POST /validate/` returns `success`
- Phase 3: `POST /sync/` polls Cost Explorer; `GET /costs/summary/` returns real data
- Phase 4: `GET /recommendations/` returns findings with estimated savings
- Phase 5: Dashboard renders cost charts; HTMX refresh updates without page reload
- Phase 6: `pip install cloudcost-cli && cloudcost costs summary` returns formatted output
- Phase 7: Creating a 6th account on a 5-account-limit plan returns 402
