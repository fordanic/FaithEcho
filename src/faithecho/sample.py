"""Share final caption deltas and ordered speech in a short, in-memory trial."""

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Caption:
    original: str
    translation: str
    # Monotonic time of the latest final Swedish word, if supplied.
    source_end: float | None


@dataclass(frozen=True)
class Speech:
    pcm: bytes
    source_end: float | None


type Event = tuple[str, Caption | Speech]
type Translator = Callable[[str, bytes], AsyncIterator[Caption]]
type Synthesizer = Callable[[str, str], Awaitable[bytes]]


@dataclass(frozen=True)
class Phrase:
    text: str
    source_end: float | None
    started: float


class Phrases:
    """Split final translation deltas identically for the trial and live service."""

    def __init__(self) -> None:
        self.pending = ""
        self.started = 0.0
        self.end: float | None = None

    def add(self, text: str, end: float | None) -> list[Phrase]:
        if not text:
            return []
        if not self.pending:
            self.started = time.monotonic()
        self.pending += text
        self.end = end
        ready = []
        while len(self.pending) > 100:
            boundary = self.pending.rfind(" ", 1, 101)
            if boundary < 0:
                boundary = 100
            part = self.pending[:boundary].strip()
            if part:
                ready.append(Phrase(part, end, self.started))
            self.pending = self.pending[boundary:].lstrip()
            self.started = time.monotonic()
        if self.pending.rstrip().endswith((".", "!", "?")):
            ready.extend(self.flush())
        return ready

    def flush(self) -> list[Phrase]:
        text, self.pending = self.pending.strip(), ""
        return [Phrase(text, self.end, self.started)] if text else []


async def run_sample(
    pcm: bytes,
    translate: Translator,
    speak: Synthesizer,
    listeners: Sequence[Callable[[Event], None]],
) -> None:
    """Listeners must enqueue or collect events without blocking the producers."""

    def publish(event: Event) -> None:
        for receive in listeners:
            receive(event)

    async def stream(language: str) -> None:
        phrases: asyncio.Queue[Phrase | None] = asyncio.Queue()
        split = Phrases()

        async def synthesize() -> None:
            while (phrase := await phrases.get()) is not None:
                publish((language, Speech(await speak(language, phrase.text), phrase.source_end)))

        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(synthesize())
            async for delta in translate(language, pcm):
                publish((language, delta))
                for phrase in split.add(delta.translation, delta.source_end):
                    phrases.put_nowait(phrase)
            for phrase in split.flush():
                phrases.put_nowait(phrase)
            phrases.put_nowait(None)

    async with asyncio.TaskGroup() as tasks:
        for language in ("en", "fr"):
            tasks.create_task(stream(language))
