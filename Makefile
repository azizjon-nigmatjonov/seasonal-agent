.PHONY: install env dev test lint
install:
	uv sync
# Creates .env with the tokens of ../seasonal-backend/.env
env:
	uv run python scripts/make_env.py
dev:
	uv run seasonal-agent
test:
	uv run pytest
lint:
	uv run ruff check . && uv run ruff format --check .
