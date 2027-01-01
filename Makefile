UV ?= uv
PORT ?= 8000
RUN = $(UV) run --locked

.PHONY: check sync run format lint typecheck test

check: sync lint typecheck test

sync:
	$(UV) sync --locked

run:
	$(RUN) python -m http.server $(PORT) --bind 127.0.0.1 --directory src/faithecho/static

format:
	$(RUN) ruff format .

lint:
	$(RUN) ruff format --check .
	$(RUN) ruff check .

typecheck:
	$(RUN) mypy

test:
	$(RUN) pytest
