# CloudCost

Track and analyze AWS cloud costs across multiple accounts from a single dashboard.

- **Web UI** — charts, service and region breakdowns, account management
- **CLI** — `cloudcost` command for scripting and daily use
- **API** — REST API with JWT auth for programmatic access
- **Scheduled polling** — Celery Beat fetches costs from AWS Cost Explorer daily

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start (Docker)](#quick-start-docker)
3. [Manual Server Setup](#manual-server-setup)
4. [CLI Installation](#cli-installation)
5. [First-Time Setup](#first-time-setup)
6. [Connecting an AWS Account](#connecting-an-aws-account)
7. [Viewing Cost Data](#viewing-cost-data)
8. [Scheduled Polling](#scheduled-polling)
9. [Development](#development)

---

## Prerequisites

- Python 3.12+
- PostgreSQL 14+ (or use Docker)
- Redis 7+ (or use Docker)
- An AWS account with Cost Explorer enabled
- `uv` package manager — `pip install uv` or `brew install uv`

---

## Quick Start (Docker)

The fastest way to run the server:

```bash
git clone <repo>
cd cloud_cost_optimization

# Create a .env file (see Environment Variables below)
cp .env.example .env   # edit with your values

docker compose up -d
docker compose exec web uv run python manage.py migrate
docker compose exec web uv run python manage.py createsuperuser
```

The web UI is now at **http://localhost:8000**. Register an account at http://localhost:8000/register/.

---

## Manual Server Setup

### 1. Install dependencies

```bash
git clone <repo>
cd cloud_cost_optimization
uv sync
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```ini
SECRET_KEY=your-secret-key-at-least-50-chars
CREDENTIAL_ENCRYPTION_KEY=your-fernet-key   # see below
DATABASE_URL=postgresql://user:pass@localhost:5432/cloudcost  # pragma: allowlist secret
REDIS_URL=redis://localhost:6379/0
DJANGO_SETTINGS_MODULE=config.settings.development
```

Generate the required keys:

```bash
# Django secret key
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# Fernet encryption key (for stored AWS credentials)
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 3. Set up the database

```bash
createdb cloudcost
uv run python manage.py migrate
```

### 4. Start the server

```bash
# Terminal 1 — Django dev server
uv run python manage.py runserver

# Terminal 2 — Celery worker (required for async polling)
uv run celery -A config.celery worker -l info

# Terminal 3 — Celery Beat scheduler (required for scheduled polling)
uv run celery -A config.celery beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

---

## CLI Installation

Install the CLI globally using `uv tool`:

```bash
uv tool install ".[cli]"
```

Or install into the project venv and run with `uv run`:

```bash
uv pip install -e ".[cli]"
uv run cloudcost --help
```

---

## First-Time Setup

### Option A — Interactive wizard

```bash
cloudcost init
```

This prompts for the API URL, email, and password, then saves everything to `~/.config/cloudcost/config.toml`.

### Option B — Register a new account

If you don't have an account yet:

```bash
cloudcost register
```

This creates a user account and organization, then logs you in automatically.

### Option C — Log in to an existing account

```bash
cloudcost login --email you@example.com
```

### Check your config

```bash
cloudcost config --show
```

---

## Connecting an AWS Account

### Step 1 — Create an IAM user in AWS

In the AWS Console:

1. Go to **IAM → Users → Create user**
2. Name it `cloudcost-reader` (or similar)
3. Attach the policy **ReadOnlyAccess** (or a custom policy — see below)
4. Go to the user → **Security credentials → Create access key**
5. Select **Application running outside AWS**, create the key, and copy both values

Minimum IAM policy if you prefer least-privilege:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ce:GetCostAndUsage",
        "ce:GetDimensionValues"
      ],
      "Resource": "*"
    }
  ]
}
```

### Step 2 — Add the account in CloudCost

```bash
cloudcost accounts add
```

You'll be prompted for:
- Account name (e.g. `Production`)
- AWS account ID (12-digit number from the AWS Console top-right)
- Access key ID
- Secret access key

Credentials are encrypted with Fernet before being stored.

### Step 3 — Poll cost data

```bash
# List accounts to find the account ID
cloudcost accounts list

# Trigger a one-time poll
cloudcost costs poll <account-id>
```

Or poll all accounts immediately from the server:

```bash
uv run python manage.py poll_costs
```

---

## Viewing Cost Data

### Web dashboard

Open **http://localhost:8000** and sign in. The dashboard shows:

- Total spend for the last 30 days
- Cost by AWS service (top 10)
- Cost by region
- Daily spend trend chart

Use the org switcher in the sidebar to switch between organizations.

### CLI

```bash
# Last 30 days (default)
cloudcost costs summary

# Custom date range
cloudcost costs summary --start 2026-01-01 --end 2026-03-31

# Filter to a single account
cloudcost costs summary --account-id <uuid>
```

### API

```bash
# Get a JWT token
curl -X POST http://localhost:8000/api/v1/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "yourpassword"}' # pragma: allowlist secret

# Fetch cost summary
curl http://localhost:8000/api/v1/orgs/<slug>/costs/summary/?start=2026-01-01 \
  -H "Authorization: Bearer <access_token>"
```

---

## Scheduled Polling

When Celery Beat is running, costs are polled automatically every day at **02:00 UTC** for all active accounts.

The schedule is stored in the database and can be adjusted via the Django admin at `/admin/` under **Periodic tasks**.

To run a one-time manual poll for all accounts:

```bash
uv run python manage.py poll_costs

# Poll a specific account
uv run python manage.py poll_costs --account-id <uuid>

# Poll with a custom lookback window
uv run python manage.py poll_costs --days 90
```

---

## Development

### Run tests

```bash
uv run pytest
```

### Lint and format

```bash
uv run ruff check .
uv run ruff format .
```

### Apply migrations

```bash
uv run python manage.py makemigrations
uv run python manage.py migrate
```

### Django admin

Create a superuser and visit http://localhost:8000/admin/:

```bash
uv run python manage.py createsuperuser
```

### Environment Variables Reference

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | Yes | Django secret key (50+ random chars) |
| `CREDENTIAL_ENCRYPTION_KEY` | Yes | Fernet key for encrypting AWS credentials |
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `REDIS_URL` | Yes | Redis connection string |
| `DJANGO_SETTINGS_MODULE` | Yes | `config.settings.development` or `config.settings.production` |
| `ALLOWED_HOSTS` | Production | Comma-separated list of allowed hostnames |
| `CORS_ALLOWED_ORIGINS` | Optional | Allowed CORS origins for API access |
