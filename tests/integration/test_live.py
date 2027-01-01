import asyncio
import logging
from collections.abc import AsyncIterator

import pytest
from aiohttp import ClientResponse, ClientSession, web
from aiohttp.test_utils import TestServer

from faithecho import providers
from faithecho.captions import Captions, attendee_app
from faithecho.live import relay


async def event(response: ClientResponse) -> str:
    line = await response.content.readline()
    assert await response.content.readline() == b"\n"
    return line.decode()


def test_shared_streams_emit_before_feed_ends_without_logging_content(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    targets: list[str] = []
    spoken: list[tuple[str, str]] = []
    complete = asyncio.Event()
    release = asyncio.Event()

    async def audio() -> AsyncIterator[bytes]:
        yield b"private-audio"
        await release.wait()
        yield b"last-frame"

    async def speak(language: str, text: str) -> bytes:
        spoken.append((language, text))
        if len(spoken) == 2:
            complete.set()
        return b"private-speech"

    async def stream(request: web.Request) -> web.WebSocketResponse:
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        language = (await socket.receive_json())["translation"]["target_language"]
        targets.append(language)
        assert await socket.receive_bytes() == b"private-audio"
        await socket.send_json({"tokens": [{"text": "private-" + language, "is_final": True}]})
        await socket.send_json(
            {
                "tokens": [
                    {
                        "text": "translation-" + language,
                        "is_final": True,
                        "translation_status": "translation",
                    },
                ]
            }
        )
        assert await socket.receive_bytes() == b"last-frame"
        assert await socket.receive_str() == ""
        await socket.send_json({"finished": True})
        return socket

    async def scenario() -> None:
        feed = Captions(speak=speak)
        provider = web.Application()
        provider.router.add_get("/", stream)
        async with (
            asyncio.timeout(5),
            TestServer(provider) as upstream,
            TestServer(attendee_app(feed)) as server,
            ClientSession() as http,
        ):
            monkeypatch.setitem(providers.SONIOX, "eu", str(upstream.make_url("/")))
            client = providers.Providers(http, "private-key", "")
            url = server.make_url("/events/en")
            async with http.get(url) as first, http.get(url) as second:
                assert first.headers["Cache-Control"] == "no-store"
                for response in (first, second):
                    assert "waiting" in await event(response)
                async with asyncio.TaskGroup() as tasks:
                    tasks.create_task(relay(feed, audio(), client.translate))
                    for response in (first, second):
                        assert "live" in await event(response)
                        assert await event(response) == 'data: {"text": "", "sv": "private-en"}\n'
                        assert await event(response) == 'data: {"text": "translation-en"}\n'
                    assert not spoken  # Flush the unpunctuated tail when each stream ends.
                    release.set()
                await complete.wait()
                assert sorted(spoken) == [("en", "translation-en"), ("fr", "translation-fr")]
                assert "interrupted" in await event(first)
                feed.end()
                assert "waiting" in await event(first)
            assert sorted(targets) == ["en", "fr"]

    asyncio.run(scenario())
    captured = capsys.readouterr()
    assert "private-" not in caplog.text + captured.out + captured.err
    assert "translation-en" not in caplog.text + captured.out + captured.err


def test_slow_stream_rejoins_live_and_session_end_discards_unsent_text() -> None:
    async def scenario() -> None:
        feed = Captions()
        feed.connect()
        async with (
            asyncio.timeout(5),
            TestServer(attendee_app(feed)) as server,
            ClientSession() as http,
        ):
            url = server.make_url("/events/en")
            async with http.get(url) as slow, http.get(server.make_url("/events/fr")) as other:
                assert "live" in await event(slow)
                assert "live" in await event(other)
                # Fill one outbox before its writer can run.
                for _ in range(100):
                    feed.publish("en", "old")
                feed.publish("fr", "Maintenant")
                assert "Maintenant" in await event(other)
                assert await slow.read() == b""
                async with http.get(url) as fresh:
                    assert "live" in await event(fresh)
                    feed.publish("en", "discard")
                    feed.end()
                    assert "waiting" in await event(fresh)
                    feed.connect()
                    feed.publish("en", "new")
                    assert "live" in await event(fresh)
                    assert "new" in await event(fresh)

    asyncio.run(scenario())
