.PHONY: install test test-unit test-integration test-edge coverage clean help

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies
	pip install -r requirements.txt

test: ## Run all tests
	pytest

test-unit: ## Run unit tests only
	pytest -m unit

test-integration: ## Run integration tests only
	pytest -m integration

test-edge: ## Run edge case tests only
	pytest -m edge

coverage: ## Run tests with coverage report
	pytest --cov=azure-vote --cov-report=term-missing --cov-report=html --cov-report=xml

coverage-report: ## Open HTML coverage report
	open htmlcov/index.html 2>/dev/null || xdg-open htmlcov/index.html 2>/dev/null || echo "Please open htmlcov/index.html manually"

clean: ## Clean up test artifacts
	rm -rf htmlcov/
	rm -f coverage.xml
	rm -f .coverage
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

test-verbose: ## Run tests with verbose output
	pytest -vv

test-fail-fast: ## Run tests and stop on first failure
	pytest -x

test-parallel: ## Run tests in parallel (requires pytest-xdist)
	pip install pytest-xdist || true
	pytest -n auto