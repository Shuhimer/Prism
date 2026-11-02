.PHONY: help setup api web test build check

PYTHON ?= python3
VENV_PYTHON := .venv/bin/python

help:
	@echo "make setup  - Install locked development dependencies"
	@echo "make api    - Start FastAPI on http://127.0.0.1:8000"
	@echo "make web    - Start React on http://localhost:5173"
	@echo "make check  - Run API tests and build the frontend"

setup:
	$(PYTHON) -m venv .venv
	$(VENV_PYTHON) -m pip install -r backend/requirements-dev.lock
	$(VENV_PYTHON) -m pip install --no-deps -e ./backend
	cd frontend && npm ci

api:
	$(VENV_PYTHON) -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

web:
	cd frontend && npm run dev

test:
	$(VENV_PYTHON) -m pytest backend/tests -q

build:
	cd frontend && npm run build

check: test build

.PHONY: cluster-up cluster-test cluster-down
cluster-up:
	$(VENV_PYTHON) tools/cluster_infra.py up

cluster-test:
	PRISM_RUN_CLUSTER_TESTS=1 $(VENV_PYTHON) -m pytest backend/tests/cluster -v

cluster-down:
	$(VENV_PYTHON) tools/cluster_infra.py down
