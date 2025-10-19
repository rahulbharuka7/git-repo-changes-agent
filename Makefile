# Git Changes Agent Makefile

.PHONY: help install test lint format clean run-local setup-dev

# Default target
help:
	@echo "Git Changes Agent - Available commands:"
	@echo ""
	@echo "  install     Install dependencies"
	@echo "  test        Run test suite"
	@echo "  test-cov    Run tests with coverage"
	@echo "  lint        Run linting checks"
	@echo "  format      Format code"
	@echo "  clean       Clean temporary files"
	@echo "  run-local   Run agent locally (requires BASE_SHA and HEAD_SHA)"
	@echo "  setup-dev   Setup development environment"
	@echo ""
	@echo "Local testing example:"
	@echo "  make run-local BASE_SHA=abc123 HEAD_SHA=def456"

# Installation
install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements.txt
	pip install -e .[dev]

# Testing
test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=scripts --cov-report=html --cov-report=term

test-integration:
	pytest tests/test_integration.py -v

# Code quality
lint:
	mypy scripts/
	black --check scripts/ tests/
	isort --check-only scripts/ tests/

format:
	black scripts/ tests/
	isort scripts/ tests/

# Cleanup
clean:
	rm -rf __pycache__/
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	rm -rf .coverage
	rm -rf artifacts/
	find . -name "*.pyc" -delete
	find . -name "*.pyo" -delete

# Local development
setup-dev: install-dev
	@echo "Setting up development environment..."
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env file - please configure it"; fi
	mkdir -p artifacts
	@echo "Development environment ready!"

# Local testing
run-local:
	@if [ -z "$(BASE_SHA)" ] || [ -z "$(HEAD_SHA)" ]; then \
		echo "Error: BASE_SHA and HEAD_SHA are required"; \
		echo "Usage: make run-local BASE_SHA=abc123 HEAD_SHA=def456"; \
		exit 1; \
	fi
	@echo "Running Git Changes Agent locally..."
	@echo "Base SHA: $(BASE_SHA)"
	@echo "Head SHA: $(HEAD_SHA)"
	mkdir -p artifacts
	python scripts/collect_diff.py --base $(BASE_SHA) --head $(HEAD_SHA) --event push --output artifacts/diff.json
	python scripts/plan_readme_update.py --diff artifacts/diff.json --readme README.md --output artifacts/plan.json
	python scripts/apply_readme_patch.py --plan artifacts/plan.json --readme README.md --dry-run

# Run with actual changes (no dry-run)
run-local-apply:
	@if [ -z "$(BASE_SHA)" ] || [ -z "$(HEAD_SHA)" ]; then \
		echo "Error: BASE_SHA and HEAD_SHA are required"; \
		echo "Usage: make run-local-apply BASE_SHA=abc123 HEAD_SHA=def456"; \
		exit 1; \
	fi
	@echo "Running Git Changes Agent locally with changes..."
	mkdir -p artifacts
	python scripts/collect_diff.py --base $(BASE_SHA) --head $(HEAD_SHA) --event push --output artifacts/diff.json
	python scripts/plan_readme_update.py --diff artifacts/diff.json --readme README.md --output artifacts/plan.json
	python scripts/apply_readme_patch.py --plan artifacts/plan.json --readme README.md

# Quick test with last commit
test-last-commit:
	@echo "Testing with last commit..."
	$(eval HEAD_SHA := $(shell git rev-parse HEAD))
	$(eval BASE_SHA := $(shell git rev-parse HEAD~1))
	make run-local BASE_SHA=$(BASE_SHA) HEAD_SHA=$(HEAD_SHA)

# Validate configuration
validate-config:
	@echo "Validating configuration..."
	@python -c "import os; print('LLM_PROVIDER:', os.getenv('LLM_PROVIDER', 'Not set'))"
	@python -c "import os; print('LLM_MODEL:', os.getenv('LLM_MODEL', 'Not set'))"
	@python -c "import os; print('LLM_API_KEY:', 'Set' if os.getenv('LLM_API_KEY') else 'Not set')"

# Demo workflow
demo:
	@echo "Running demo workflow..."
	@echo "This will create a sample diff and show how the agent works"
	mkdir -p artifacts
	@echo "Creating sample diff..."
	@echo '{"base":"demo123","head":"demo456","files":[{"path":"src/api.py","status":"M","language":"python","hunks":[{"old_start":1,"old_lines":0,"new_start":1,"new_lines":3,"patch":"+def hello_world():\n+    return \"Hello, World!\"\n+"}]}],"commit_messages":["feat: add hello world function"],"pr":null}' > artifacts/demo_diff.json
	@echo "Planning updates..."
	python scripts/plan_readme_update.py --diff artifacts/demo_diff.json --readme README.md --output artifacts/demo_plan.json --dry-run || echo "Demo completed (LLM may not be configured)"

# CI helpers
ci-test: install test lint

ci-integration: install test-integration

# Documentation
docs:
	@echo "Generating documentation..."
	@echo "See README.md for usage instructions"
	@echo "API documentation available in docstrings"

# Version info
version:
	@python -c "import sys; print(f'Python: {sys.version}')"
	@python -c "import scripts.utils.models; print('Git Changes Agent: 0.1.0')"

# Check dependencies
check-deps:
	@echo "Checking dependencies..."
	@python -c "import pydantic; print(f'Pydantic: {pydantic.__version__}')"
	@python -c "import click; print(f'Click: {click.__version__}')"
	@python -c "import httpx; print(f'HTTPX: {httpx.__version__}')"
	@echo "All dependencies OK"
