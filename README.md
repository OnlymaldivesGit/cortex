# Cortex

AI signal intelligence platform that monitors GitHub, HuggingFace, job boards, and news for buyer signals, scores them against your ICP, and generates grounded outreach emails via a 4-agent LLM pipeline.

---

## Architecture

```
ingestion/workers/   → 4 async workers (GitHub, HF, Jobs, News)
normalisation/       → dedup (Redis) → entity resolution → freshness scoring
scoring/             → signal strength + ICP fit → final score
generation/          → Researcher → Critic → Copywriter → Eval Judge
api/                 → FastAPI REST API (async SQLAlchemy)
workers/             → Celery beat + worker (6h ingestion schedule)
frontend/            → React 18 + Tailwind + TanStack Query dashboard
db/                  → SQLAlchemy ORM → Neon/Postgres + Alembic migrations
```

---

## Setup

### 1. Clone and create virtualenv

```bash
git clone <repo-url>
cd cortex/cortex
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.template .env
```

Fill in `.env`:

| Variable | Where to get it |
|---|---|
| `GITHUB_TOKEN` | GitHub → Settings → Developer settings → Personal access tokens |
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/) |
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com/) |
| `NEWS_API_KEY` | [newsapi.org](https://newsapi.org/) |
| `BING_SEARCH_API_KEY` | Azure Portal → Bing Search resource |
| `LANGSMITH_API_KEY` | [smith.langchain.com](https://smith.langchain.com/) |
| `UPSTASH_REDIS_URL` | [console.upstash.com](https://console.upstash.com/) → Redis → REST URL |
| `DATABASE_URL` | Neon console → Connection string (add `+asyncpg` after `postgresql`) |

### 3. Start infrastructure

```bash
docker-compose up -d      # starts Postgres (5432) + Redis (6379)
```

### 4. Run database migrations

```bash
alembic upgrade head
```

---

## Running Locally (5 terminal tabs)

**Tab 1 — Infrastructure**
```bash
docker-compose up
```

**Tab 2 — API server**
```bash
uvicorn api.main:app --reload --port 8000
```

**Tab 3 — Celery worker**
```bash
celery -A workers.celery_app worker --loglevel=info
```

**Tab 4 — Celery beat scheduler**
```bash
celery -A workers.celery_app beat --loglevel=info
```

**Tab 5 — Frontend dev server**
```bash
cd frontend && npm install && npm run dev
```

Or use the Makefile shortcut (requires `npm install -g concurrently`):
```bash
make dev
```

---

## First Run

### 1. Seed ICP config

```bash
python scripts/seed_icp.py
```

Or POST manually:

```bash
curl -X POST http://localhost:8000/icp \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "default",
    "target_company_sizes": ["11-50", "51-200"],
    "target_roles": ["Head of AI", "ML Platform Engineer", "MLOps Engineer", "CTO"],
    "target_tech_stack": ["PyTorch", "LangChain", "Pinecone", "Kubernetes", "AWS", "Hugging Face"],
    "excluded_domains": [],
    "target_geos": ["US", "Europe"]
  }'
```

### 2. Trigger first ingestion

```bash
curl -X POST "http://localhost:8000/pipeline/run?customer_id=default"
```

### 3. Open dashboard

```
http://localhost:5173
```

### 4. Run smoke test (optional)

Validates the full pipeline end-to-end without Celery:

```bash
python scripts/test_pipeline.py
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Service health + trigger/draft counts |
| `GET` | `/triggers` | List triggers (filter: `?status=scored`) |
| `GET` | `/triggers/{id}` | Trigger detail + signals |
| `POST` | `/triggers/{id}/regenerate` | Re-queue for generation |
| `DELETE` | `/triggers/{id}` | Mark as discarded |
| `GET` | `/drafts` | List drafts (filter: `?status=ready`) |
| `GET` | `/drafts/{id}` | Draft + full trigger context |
| `PATCH` | `/drafts/{id}` | Edit subject/body |
| `POST` | `/drafts/{id}/approve` | Mark approved |
| `POST` | `/drafts/{id}/discard` | Mark discarded |
| `GET` | `/icp/{customer_id}` | Get ICP config |
| `POST` | `/icp` | Create ICP config |
| `PUT` | `/icp/{customer_id}` | Update ICP config |
| `POST` | `/pipeline/run` | Trigger ingestion pipeline |
| `GET` | `/pipeline/status` | Celery worker + queue status |

Interactive docs: `http://localhost:8000/docs`

---

## Production Build

```bash
make build          # builds frontend/dist
uvicorn api.main:app --port 8000   # serves SPA + API from single process
```

---

## Makefile Targets

```bash
make dev      # run all 4 processes with concurrently
make build    # build React app
make test     # run end-to-end smoke test
make worker   # start Celery worker + beat
make seed     # POST default ICP config to running API
```
