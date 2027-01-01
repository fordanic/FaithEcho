import asyncio

import pytest

from faithecho.sample import Caption, Event, Speech
from faithecho.sessions import Sessions


def test_reconnect_cancels_expiry_and_next_loss_gets_two_minutes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        loop = asyncio.get_running_loop()
        now = loop.time()
        monkeypatch.setattr(loop, "time", lambda: now)

        async def advance(seconds: float) -> None:
            nonlocal now
            now += seconds
            # Let due timers run before continuing, without waiting in real time.
            ready = asyncio.Event()
            loop.call_soon(ready.set)
            await ready.wait()

        sessions = Sessions[list[Event]](list, list.clear)
        sessions.disconnect()
        assert sessions.current is None
        assert not sessions.interrupted
        first = sessions.connect()
        first.append(("en", Caption("Hej", "Hello", None)))
        first.append(("fr", Speech(b"synthetic", None)))
        sessions.disconnect()
        assert sessions.interrupted
        await advance(90)
        assert sessions.connect() is first
        assert not sessions.interrupted
        await advance(30)
        assert sessions.current is first
        assert len(first) == 2

        sessions.disconnect()
        await advance(90)
        sessions.disconnect()  # Duplicate loss must not extend the deadline.
        await advance(29)
        assert sessions.current is first
        assert len(first) == 2
        await advance(1)
        assert first == []
        assert sessions.current is None
        assert not sessions.interrupted
        await advance(10)
        second = sessions.connect()
        assert second is not first
        assert second == []

    asyncio.run(scenario())


@pytest.mark.parametrize("delay", [120, 121])
def test_reconnect_after_deadline_before_timer_runs(
    monkeypatch: pytest.MonkeyPatch, delay: int
) -> None:
    async def scenario() -> None:
        loop = asyncio.get_running_loop()
        now = loop.time()
        monkeypatch.setattr(loop, "time", lambda: now)
        ended: list[object] = []
        sessions = Sessions(object, ended.append)
        first = sessions.connect()
        sessions.disconnect()
        now += delay
        second = sessions.connect()
        assert second is not first
        assert ended == [first]
        assert sessions.current is second
        assert not sessions.interrupted
        sessions.close()
        sessions.close()
        assert ended == [first, second]
        assert sessions.current is None

    asyncio.run(scenario())
