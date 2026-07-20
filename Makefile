VENV ?= .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PORT ?= 8000
IMAGE ?= pr-sentinel:local

.DEFAULT_GOAL := help

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

$(VENV): ## Create the virtualenv
	python3 -m venv $(VENV)

.PHONY: install
install: $(VENV) ## Install the project with dev + server extras
	$(PIP) install -e ".[dev,server]"

.PHONY: lint
lint: ## Lint + format check
	$(VENV)/bin/ruff check src tests
	$(VENV)/bin/ruff format --check src tests

.PHONY: fmt
fmt: ## Auto-format and fix lint
	$(VENV)/bin/ruff check --fix src tests
	$(VENV)/bin/ruff format src tests

.PHONY: typecheck
typecheck: ## Run mypy (strict)
	$(VENV)/bin/mypy

.PHONY: test
test: ## Run the test suite
	$(VENV)/bin/pytest

.PHONY: check
check: lint typecheck test ## Everything CI runs

.PHONY: run
run: ## Run the webhook server locally (loads .env)
	$(VENV)/bin/pr-sentinel-server

.PHONY: tunnel
tunnel: ## Expose the local server with cloudflared
	cloudflared tunnel --url http://localhost:$(PORT)

.PHONY: smoke
smoke: ## Hit /healthz on the running server
	curl -fsS http://localhost:$(PORT)/healthz && echo

.PHONY: build
build: ## Build the Docker image
	docker build -t $(IMAGE) .

.PHONY: docker-run
docker-run: ## Run the image locally (pass env with --env-file .env)
	docker run --rm -p $(PORT):8000 --env-file .env $(IMAGE)

.PHONY: deploy-fly
deploy-fly: ## Deploy to Fly.io (requires flyctl + fly secrets set)
	fly deploy

.PHONY: sample-report
sample-report: ## Regenerate the sample HTML report used in docs
	$(VENV)/bin/pr-sentinel analyze --diff tests/fixtures/sample.diff -f html > docs/sample-report.html

.PHONY: clean
clean: ## Remove caches and build artifacts
	rm -rf .mypy_cache .ruff_cache .pytest_cache .coverage dist build *.egg-info
