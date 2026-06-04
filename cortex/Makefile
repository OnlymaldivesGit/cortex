.PHONY: dev build test worker seed

# Run all 5 processes concurrently (requires: npm install -g concurrently)
dev:
	concurrently \
	  --names "API,WORKER,BEAT,FRONTEND" \
	  --prefix-colors "cyan,yellow,magenta,green" \
	  "uvicorn api.main:app --reload --port 8000" \
	  "celery -A workers.celery_app worker --loglevel=info" \
	  "celery -A workers.celery_app beat --loglevel=info" \
	  "cd frontend && npm run dev"

# Build React app for production
build:
	cd frontend && npm run build

# Run end-to-end smoke test
test:
	python scripts/test_pipeline.py

# Start Celery worker + beat together
worker:
	concurrently \
	  --names "WORKER,BEAT" \
	  --prefix-colors "yellow,magenta" \
	  "celery -A workers.celery_app worker --loglevel=info" \
	  "celery -A workers.celery_app beat --loglevel=info"

# Seed the default ICP config (API must be running)
seed:
	python scripts/seed_icp.py
