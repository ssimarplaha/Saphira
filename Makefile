PYTHON ?= python3
PIP_AUDIT ?= $(PYTHON) -m pip_audit
NPM ?= npm

.PHONY: format lint typecheck test frontend-check line-counts build audit check

format:
	$(PYTHON) -m ruff format src tests
	$(NPM) run typecheck

lint:
	$(PYTHON) -m ruff check src tests

typecheck:
	$(PYTHON) -m mypy

test:
	$(PYTHON) -m pytest --cov=athena --cov-report=term-missing

frontend-check:
	$(NPM) run lint
	$(NPM) run typecheck
	$(NPM) run test
	$(NPM) run build

line-counts:
	$(PYTHON) scripts/check_line_counts.py

build:
	$(PYTHON) -m build
	$(PYTHON) scripts/check_wheel_contents.py dist/*.whl
	$(PYTHON) -m compileall src

audit:
	$(PIP_AUDIT) -r requirements.txt

check: lint typecheck test frontend-check line-counts build audit
