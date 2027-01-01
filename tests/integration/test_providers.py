import asyncio
import base64
import io
import wave

import pytest
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer

from faithecho import providers
from faithecho.sample import Caption, Event, Speech, run_sample


def test_two_streams_and_speech_over_local_connections(monkeypatch: pytest.MonkeyPatch) -> None:
    pcm = bytes(320)
    wav = io.BytesIO()
    with wave.open(wav, "wb") as audio:
        audio.setparams((1, 2, 24000, 0, "NONE", ""))
        audio.writeframes(pcm)
    targets = {"en": "Hello!", "fr": "Bonjour!"}

    async def stream(request: web.Request) -> web.WebSocketResponse:
        assert request.headers["Authorization"] == "Bearer synthetic"
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        config = await ws.receive_json()
        assert config["language_hints"] == ["sv"]
        assert config["sample_rate"] == 16000
        assert await ws.receive_bytes() == pcm
        assert await ws.receive_str() == ""
        await ws.send_json(
            {
                "tokens": [
                    {
                        "text": "Hej!",
                        "is_final": True,
                        "translation_status": "original",
                        "end_ms": 10,
                    },
                    {"text": "draft", "is_final": False, "translation_status": "translation"},
                ]
            }
        )
        target = config["translation"]["target_language"]
        await ws.send_json(
            {
                "tokens": [
                    {
                        "text": targets[target],
                        "is_final": True,
                        "translation_status": "translation",
                    },
                    {"text": "<end>", "is_final": True},
                ],
                "finished": True,
            }
        )
        return ws

    async def voice(request: web.Request) -> web.Response:
        assert request.headers["X-Goog-Api-Key"] == "test-key"
        body = await request.json()
        assert body["input"]["text"] == targets[body["voice"]["languageCode"][:2]]
        return web.json_response({"audioContent": base64.b64encode(wav.getvalue()).decode()})

    async def scenario() -> None:
        app = web.Application()
        app.router.add_get("/stream", stream)
        app.router.add_post("/speech", voice)
        events: list[Event] = []
        async with TestServer(app) as server, ClientSession() as session:
            monkeypatch.setitem(providers.SONIOX, "eu", str(server.make_url("/stream")))
            monkeypatch.setattr(providers, "GOOGLE", str(server.make_url("/speech")))
            client = providers.Providers(session, "synthetic", "test-key")
            async with asyncio.timeout(3):
                await run_sample(pcm, client.translate, client.speak, [events.append])
        for lang, text in targets.items():
            first, second, speech = [event for language, event in events if lang == language]
            assert isinstance(first, Caption) and first.source_end is not None
            assert first == Caption("Hej!", "", first.source_end)
            assert second == Caption("", text, first.source_end)
            assert speech == Speech(pcm, first.source_end)

    asyncio.run(scenario())


def test_soniox_region_defaults_to_eu_and_us_requires_explicit_selection() -> None:
    async def scenario() -> None:
        async with ClientSession() as session:
            eu = providers.Providers(session, "synthetic", "test-key")
            us = providers.Providers(session, "synthetic", "test-key", region="us")
            assert eu.endpoint == "wss://stt-rt.eu.soniox.com/transcribe-websocket"
            assert us.endpoint == "wss://stt-rt.soniox.com/transcribe-websocket"
            with pytest.raises(ValueError):
                providers.Providers(session, "synthetic", "test-key", region="auto")

    asyncio.run(scenario())


def test_soniox_billing_errors_are_actionable_without_echoing_provider_data() -> None:
    error = providers.soniox_error(402, "organization_balance_exhausted")
    assert str(error) == "Soniox 402. Organisation balance exhausted. Add credit in the console."
    assert (
        str(providers.soniox_error(402, "private text"))
        == "Soniox 402. Check project billing and usage limits."
    )
    assert (
        str(providers.soniox_error(401, None))
        == "Soniox 401. Check the key and its project region."
    )
    assert str(providers.soniox_error("private text", None)) == "Soniox request failed."
