"""Own one service session across brief interruptions of the RTMP feed."""

import asyncio
from collections.abc import Callable

INTERRUPTION_SECONDS = 120


class Sessions[T]:
    """Create state on first audio and release it on timeout or shutdown."""

    def __init__(self, start: Callable[[], T], release: Callable[[T], None]) -> None:
        self._start = start
        self._release = release
        self._current: T | None = None
        self._expiry: asyncio.TimerHandle | None = None

    @property
    def current(self) -> T | None:
        return self._current

    @property
    def interrupted(self) -> bool:
        return self._expiry is not None

    def connect(self) -> T:
        if self._expiry is not None:
            # A ready socket may run before a timer due on the same loop turn.
            if asyncio.get_running_loop().time() >= self._expiry.when():
                self.close()
            else:
                self._expiry.cancel()
                self._expiry = None
        if self._current is None:
            self._current = self._start()
        return self._current

    def disconnect(self) -> None:
        if self._current is not None and not self.interrupted:
            loop = asyncio.get_running_loop()
            self._expiry = loop.call_later(INTERRUPTION_SECONDS, self.close)

    def close(self) -> None:
        if self._expiry is not None:
            self._expiry.cancel()
            self._expiry = None
        if self._current is not None:
            state, self._current = self._current, None
            self._release(state)
