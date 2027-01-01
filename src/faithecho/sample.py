"""Share final caption deltas and ordered speech in a short, in-memory trial."""

import asyncio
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
        phrases: asyncio.Queue[tuple[str, float | None] | None] = asyncio.Queue()

        async def synthesize() -> None:
            while (phrase := await phrases.get()) is not None:
                text, end = phrase
                publish((language, Speech(await speak(language, text), end)))

        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(synthesize())
            pending = ""
            end = None
            async for delta in translate(language, pcm):
                publish((language, delta))
                if not delta.translation:
                    continue
                pending += delta.translation
                end = delta.source_end
                while len(pending) > 100:
                    boundary = pending.rfind(" ", 1, 101)
                    if boundary < 0:
                        boundary = 100
                    if pending[:boundary].strip():
                        phrases.put_nowait((pending[:boundary].strip(), end))
                    pending = pending[boundary:].lstrip()
                if pending.rstrip().endswith((".", "!", "?")):
                    phrases.put_nowait((pending.strip(), end))
                    pending = ""
            if pending.strip():
                phrases.put_nowait((pending.strip(), end))
            phrases.put_nowait(None)

    async with asyncio.TaskGroup() as tasks:
        for language in ("en", "fr"):
            tasks.create_task(stream(language))
