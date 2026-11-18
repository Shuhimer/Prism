.PHONY: help setup setup-deps api web test build check frontend-test

PYTHON ?= python3
VENV_PYTHON := .venv/bin/python

help:
	@echo "make setup  - Install locked development dependencies"
	@echo "make api    - Start FastAPI on http://127.0.0.1:8000"
	@echo "make web    - Start React on http://localhost:5173"
	@echo "make check  - Run backend/frontend tests and build the frontend"

setup:
	$(PYTHON) -m venv .venv
	$(MAKE) setup-deps

setup-deps:
	$(VENV_PYTHON) -m pip install -r backend/requirements-dev.lock
	$(VENV_PYTHON) -m pip install --no-deps -e ./backend
	cd frontend && npm ci

api:
	$(VENV_PYTHON) -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

web:
	cd frontend && npm run dev

test: test-backend

build:
	cd frontend && npm run build

frontend-test:
	cd frontend && npm test

check: docs-check dependency-check locale-check test frontend-test build

.PHONY: cluster-up cluster-test cluster-down
cluster-up:
	$(VENV_PYTHON) tools/cluster_infra.py up

cluster-test:
	PRISM_RUN_CLUSTER_TESTS=1 $(VENV_PYTHON) -m pytest backend/tests/cluster -v

cluster-down:
	$(VENV_PYTHON) tools/cluster_infra.py down

# Examples: make test-backend MODULE=data; make test-frontend MODULE=tables
MODULE ?= all
TEST_ARGS ?= -q
.PHONY: test-backend test-frontend test-modules
test-backend:
	$(VENV_PYTHON) tools/test_modules.py backend $(MODULE) $(TEST_ARGS)

test-frontend:
	$(VENV_PYTHON) tools/test_modules.py frontend $(MODULE)

test-modules:
	$(VENV_PYTHON) tools/test_modules.py backend --list
	$(VENV_PYTHON) tools/test_modules.py frontend --list

.PHONY: docs-check
docs-check:
	$(VENV_PYTHON) tools/check_docs.py

.PHONY: dependency-check locale-check browser-check
dependency-check:
	$(VENV_PYTHON) tools/check_dependency_locks.py

locale-check:
	node scripts/check-locales.mjs

browser-check: build
	$(VENV_PYTHON) tools/improvement_acceptance.py
	$(VENV_PYTHON) tools/charts_acceptance.py
	$(VENV_PYTHON) tools/analytics_acceptance.py --surface --navigation
	$(VENV_PYTHON) tools/agent_questions_browser.py
