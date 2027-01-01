import asyncio
import base64
import json
import sys

import pytest
from aiohttp import ClientResponse, ClientSession
from aiohttp.test_utils import TestServer

from faithecho.captions import Captions, attendee_app
from faithecho.live import main


async def message(response: ClientResponse) -> dict[str, str]:
    line = await response.content.readline()
    assert await response.content.readline() == b"\n"
    fields: dict[str, str] = json.loads(line.removeprefix(b"data: "))
    return fields


def test_synthesize_once_per_language_without_replaying_pending_speech(
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls: list[tuple[str, str]] = []
    release = asyncio.Event()
    started = asyncio.Event()

    async def speak(language: str, text: str) -> bytes:
        calls.append((language, text))
        if text == "First.":
            started.set()
            await release.wait()
        return text.encode()

    async def scenario() -> None:
        feed = Captions(speak=speak)
        feed.connect()
        feed.publish("fr", "Bonjour.")
        async with (
            asyncio.timeout(5),
            TestServer(attendee_app(feed)) as server,
            ClientSession() as http,
        ):
            address = server.make_url("/speech/en")
            async with http.get(address) as first, http.get(server.make_url("/events/en")) as page:
                assert first.headers["Cache-Control"] == "no-store"
                assert "ready" in await message(first)
                assert (await message(page))["status"] == "live"
                feed.publish("en", "First.")
                await started.wait()
                feed.publish("en", " Second")
                assert (await message(page))["text"] == "First."
                assert (await message(page))["text"] == " Second"
                async with http.get(address) as late:
                    assert "ready" in await message(late)
                    feed.publish("en", " phrase.")
                    feed.disconnect()
                    feed.connect()
                    feed.publish("en", " Third.")
                    release.set()
                    for text in ("First.", "Second phrase.", "Third."):
                        packet = await message(first)
                        assert base64.b64decode(packet["pcm"]) == text.encode()
                    assert base64.b64decode((await message(late))["pcm"]) == b"Third."
                    assert [text for lang, text in calls if lang == "en"] == [
                        "First.",
                        "Second phrase.",
                        "Third.",
                    ]
                    assert calls.count(("fr", "Bonjour.")) == 1
                    feed.end()

    asyncio.run(scenario())
    assert "First." not in caplog.text
    assert "Rmlyc3Qu" not in caplog.text


@pytest.mark.parametrize("missing", ["SONIOX_API_KEY", "GOOGLE_TTS_API_KEY"])
def test_live_requires_both_keys_before_startup(
    missing: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["faithecho.live", "--live"])
    monkeypatch.setenv("SONIOX_API_KEY", "synthetic-private")
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "synthetic-private")
    monkeypatch.delenv(missing)
    with pytest.raises(SystemExit) as stopped:
        asyncio.run(main())
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert missing in error
    assert "synthetic-private" not in error


def test_failed_phrase_does_not_leak_content_or_stop_the_next_one(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def speak(language: str, text: str) -> bytes:
        if text == "Private.":
            raise RuntimeError("private-payload")
        return b"pcm!"

    async def scenario() -> None:
        feed = Captions(speak=speak)
        feed.connect()
        async with (
            asyncio.timeout(3),
            TestServer(attendee_app(feed)) as server,
            ClientSession() as http,
            http.get(server.make_url("/speech/en")) as response,
        ):
            assert "ready" in await message(response)
            feed.publish("en", "Private.")
            feed.publish("en", " Next.")
            failure = await message(response)
            assert failure["pcm"] == ""
            assert "private" not in str(failure).lower()
            assert base64.b64decode((await message(response))["pcm"]) == b"pcm!"
            feed.end()

    asyncio.run(scenario())
    assert "private-payload" not in caplog.text


def test_expiry_cancels_pending_synthesis_and_releases_unsent_phrases() -> None:
    started = asyncio.Event()
    cancelled = asyncio.Event()
    calls: list[str] = []

    async def speak(language: str, text: str) -> bytes:
        calls.append(text)
        if text == "Old.":
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        return b"pcm!"

    async def scenario() -> None:
        async with asyncio.timeout(3):
            feed = Captions(speak=speak)
            feed.connect()
            feed.publish("en", "Old.")
            feed.publish("en", "Unsent.")
            await started.wait()
            feed.disconnect()
            feed.end()
            await cancelled.wait()
            feed.connect()
            feed.publish("en", "New.")
            await asyncio.sleep(0)
            feed.end()
            assert calls == ["Old.", "New."]

    asyncio.run(scenario())
