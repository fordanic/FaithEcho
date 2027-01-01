import asyncio
from collections.abc import AsyncIterator

import pytest

from faithecho.sample import Caption, Phrase, Phrases, Speech, run_sample


def test_phrases_use_first_arrival_for_join_and_latest_source_end_for_delay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 5.0
    monkeypatch.setattr("faithecho.sample.time.monotonic", lambda: now)
    split = Phrases()
    assert split.add("First", 1) == []
    now = 8.0
    assert split.add(" phrase.", 6) == [Phrase("First phrase.", 6, 5)]
    assert split.add("a" * 101, 7) == [Phrase("a" * 100, 7, 8)]
    assert split.flush() == [Phrase("a", 7, 8)]
    assert split.flush() == []


@pytest.mark.parametrize("listeners", [1, 10])
def test_share_work_and_publish_captions_while_speech_is_blocked(listeners: int) -> None:
    streams: list[tuple[str, bytes]] = []
    requests: list[tuple[str, str]] = []
    received: list[list[tuple[str, Caption | Speech]]] = [[] for _ in range(listeners)]

    async def scenario() -> None:
        started = asyncio.Event()
        release = asyncio.Event()
        complete: set[str] = set()

        async def translate(language: str, pcm: bytes) -> AsyncIterator[Caption]:
            streams.append((language, pcm))
            yield Caption("Hej.", "Hello." if language == "en" else "Bonjour.", 1)
            await started.wait()
            yield Caption(" Tack", " Thanks" if language == "en" else " Merci", 2)
            complete.add(language)
            if complete == {"en", "fr"}:
                for log in received:
                    assert len(log) == 4 and all(isinstance(item, Caption) for _, item in log)
                release.set()

        async def speak(language: str, text: str) -> bytes:
            requests.append((language, text))
            started.set()
            await release.wait()
            return text.encode()

        async with asyncio.timeout(2):
            await run_sample(b"pcm", translate, speak, [log.append for log in received])

    asyncio.run(scenario())
    assert sorted(streams) == [("en", b"pcm"), ("fr", b"pcm")]
    assert sorted(requests) == [
        ("en", "Hello."),
        ("en", "Thanks"),
        ("fr", "Bonjour."),
        ("fr", "Merci"),
    ]
    for log in received:
        assert log == received[0]
        for language in ("en", "fr"):
            audio = [
                item.pcm for lang, item in log if lang == language and isinstance(item, Speech)
            ]
            assert audio == [text.encode() for lang, text in requests if lang == language]


def test_long_translation_splits_at_word_boundaries_without_punctuation() -> None:
    calls: list[str] = []
    words = ["Longword"] * 30

    async def stream(language: str, pcm: bytes) -> AsyncIterator[Caption]:
        for word in words:
            yield Caption("", " " + word, None)

    async def speak(language: str, text: str) -> bytes:
        if language == "en":
            calls.append(text)
        return b"pcm"

    asyncio.run(run_sample(b"pcm", stream, speak, []))
    assert len(calls) > 1
    assert " ".join(calls).split() == words
