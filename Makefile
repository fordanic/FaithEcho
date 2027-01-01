UV ?= uv
PORT ?= 8000
RUN = $(UV) run --locked

.PHONY: check sync run format lint typecheck test

check: sync lint typecheck test

sync:
	$(UV) sync --locked

run:
	$(RUN) python -m faithecho.live --port $(PORT)

format:
	$(RUN) ruff format .

lint:
	$(RUN) ruff format --check .
	$(RUN) ruff check .

typecheck:
	$(RUN) mypy

test:
	$(RUN) pytest
