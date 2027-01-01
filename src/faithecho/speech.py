"""Queue final phrases once per language, independently of caption delivery."""

import asyncio
from collections import deque
from collections.abc import Callable

from .sample import Phrase, Phrases, Synthesizer


class Voice:
    def __init__(
        self, language: str, speak: Synthesizer, deliver: Callable[[Phrase, bytes], None]
    ) -> None:
        self.language = language
        self.speak = speak
        self.deliver = deliver
        self.split = Phrases()
        self.pending: deque[Phrase] = deque()
        self.worker: asyncio.Task[None] | None = None

    def add(self, text: str, source_end: float | None) -> None:
        self._enqueue(self.split.add(text, source_end))

    def flush(self) -> None:
        self._enqueue(self.split.flush())

    def _enqueue(self, phrases: list[Phrase]) -> None:
        self.pending.extend(phrases)
        if self.pending and (self.worker is None or self.worker.done()):
            self.worker = asyncio.create_task(self._run())

    async def _run(self) -> None:
        while self.pending:
            phrase = self.pending.popleft()
            try:
                pcm = await self.speak(self.language, phrase.text)
            except Exception:
                # A synthesis failure must never expose payloads or stop captions.
                pcm = b""
            if self.worker is asyncio.current_task():
                self.deliver(phrase, pcm)

    def close(self) -> None:
        self.pending.clear()
        self.split = Phrases()
        if self.worker is not None:
            self.worker.cancel()
            self.worker = None
