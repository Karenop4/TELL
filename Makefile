.PHONY: help setup start preview synthetic real check check-python check-web check-security

STL_DATA_DIR ?= ../stl-hackathon-2026-grid-starter
MAX_SERIES ?=

help:
	@echo "TELL — VALORANT Conditional Habit Backtester"
	@echo ""
	@echo "Quick commands:"
	@echo "  make setup          Install pinned Python (uv) and Web (pnpm) dependencies"
	@echo "  make start          Regenerate synthetic demo (if needed) and start local web app"
	@echo "  make preview        Build and preview production static bundle"
	@echo "  make synthetic      Regenerate deterministic synthetic demo JSON"
	@echo "  make real           Run chronological backtest on STL_DATA_DIR -> data/aggregate"
	@echo "                      (optional: make real STL_DATA_DIR=/path MAX_SERIES=30)"
	@echo "  make check          Run full CI verification (Python + Web + E2E + security/leak)"

setup:
	uv sync --frozen
	cd web && pnpm install --frozen-lockfile

synthetic:
	uv run python -m pipeline.cli synthetic --out web/public/data/synthetic

real:
	@if [ ! -d "$(STL_DATA_DIR)" ]; then \
		echo "ERROR: STL_DATA_DIR not found at '$(STL_DATA_DIR)'."; \
		echo "Clone stl-hackathon-2026-grid-starter OUTSIDE this repo and pass STL_DATA_DIR=/path"; \
		exit 1; \
	fi
	uv run python -m pipeline.cli aggregate \
		--data-dir "$(STL_DATA_DIR)" \
		--out data/aggregate \
		--cache-dir .tell_cache \
		$(if $(MAX_SERIES),--max-series $(MAX_SERIES),)

start:
	@if [ ! -f web/public/data/synthetic/manifest.json ]; then \
		uv run python -m pipeline.cli synthetic --out web/public/data/synthetic; \
	fi
	@echo "Starting TELL web app (Synthetic Demo ready; local data/aggregate auto-mounted if present)..."
	cd web && pnpm run dev

preview:
	cd web && pnpm run build && pnpm run preview

check-python:
	uv run ruff check pipeline tests scripts
	uv run mypy pipeline tests scripts
	uv run pytest -v

check-web:
	cd web && pnpm run typecheck && pnpm run lint && pnpm run format:check && pnpm run test && pnpm run build

check-security:
	uv run python scripts/check_data_leak.py

check: check-python check-web check-security
	@echo "All TELL checks passed."
