UV ?= uv
PORT ?= 8000
RUN = $(UV) run --locked

HOST = 127.0.0.1
RTMP_PORT ?= 1935
CAPTURE_PORT ?= 8765
SONIOX_REGION ?= eu
DURATION = 135
MONITOR = 0

.PHONY: check sync run sermon-server sermon-stream browser-capture format lint typecheck test

check: sync lint typecheck test

sync:
	$(UV) sync --locked

run:
	$(RUN) python -m faithecho.live --port $(PORT)

sermon-server:
	$(RUN) --env-file .env python -m faithecho.live --live \
		--soniox-region "$(SONIOX_REGION)" --host "$(HOST)" --port "$(PORT)" --rtmp-port "$(RTMP_PORT)"

sermon-stream:
	ffmpeg -v error -re $(if $(filter full,$(DURATION)),,-t "$(DURATION)") -i local/sample_sermon.wav \
		-vn -c:a aac -f flv "rtmp://127.0.0.1:$(RTMP_PORT)/live/service" \
		$(if $(filter 1,$(MONITOR)),-f audiotoolbox -)

browser-capture:
	$(RUN) python -m faithecho.capture --port "$(CAPTURE_PORT)" --rtmp-port "$(RTMP_PORT)"

format:
	$(RUN) ruff format .

lint:
	$(RUN) ruff format --check .
	$(RUN) ruff check .

typecheck:
	$(RUN) mypy

test:
	$(RUN) pytest
