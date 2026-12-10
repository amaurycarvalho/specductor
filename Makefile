UV ?= uv

.DEFAULT_GOAL := help

.PHONY: help lint test build quality-gate

help:
	@echo "Available targets:"
	@echo "  make lint          Run Ruff lint and mypy type checks"
	@echo "  make test          Run the pytest suite"
	@echo "  make build         Build the source distribution and wheel"
	@echo "  make quality-gate  Run lint and tests (CI gate)"

lint:
	$(UV) run ruff format --check src tests migrations
	$(UV) run ruff check src tests migrations
	$(UV) run mypy

test:
	$(UV) run pytest

build:
	$(UV) build

quality-gate: lint test
