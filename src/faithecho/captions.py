"""Live-only caption subscriptions for the attendee page."""

import asyncio
import base64
import json
import time
from dataclasses import dataclass
from functools import partial
from importlib.resources import files
from ipaddress import ip_address

import segno
from aiohttp import web

from .providers import OUTPUT_RATE
from .sample import Phrase, Synthesizer
from .sessions import Sessions
from .speech import Voice

type Outbox = asyncio.Queue[bytes | None]


@dataclass(frozen=True)
class Subscriber:
    language: str
    audio: bool
    joined: float


def clear(queue: Outbox) -> None:
    while not queue.empty():
        queue.get_nowait()


class Captions:
    def __init__(self, *, demo: bool = False, speak: Synthesizer | None = None) -> None:
        self._demo = demo
        self._speak = speak
        self._clients: dict[Outbox, Subscriber] = {}
        self._sessions = Sessions(self._start, self._expired)

    def _start(self) -> dict[str, Voice]:
        if self._speak is None:
            return {}
        return {
            lang: Voice(lang, self._speak, partial(self._deliver, lang)) for lang in ("en", "fr")
        }

    def _status(self) -> bytes:
        status = "waiting" if self._sessions.current is None else "live"
        if self._sessions.interrupted:
            status = "interrupted"
        return encode(status=status, demo=self._demo)

    def connect(self) -> None:
        self._sessions.connect()
        self._send(self._status())

    def disconnect(self) -> None:
        self._sessions.disconnect()
        self._send(self._status())

    def end(self) -> None:
        self._sessions.close()

    def _expired(self, state: dict[str, Voice]) -> None:
        for voice in state.values():
            voice.close()
        for queue in self._clients:
            clear(queue)
        self._send(self._status())

    def publish(
        self, language: str, text: str, swedish: str = "", source_end: float | None = None
    ) -> None:
        voices = self._sessions.current
        if (text or swedish) and voices is not None:
            data = encode(text=text, sv=swedish) if swedish else encode(text=text)
            self._send(data, language)
            if language in voices:
                voices[language].add(text, source_end)
            elif self._demo and text:
                self._send(encode(sample=text), language, started=time.monotonic())

    def flush(self, language: str) -> None:
        voices = self._sessions.current
        if voices:
            voices[language].flush()

    def _deliver(self, language: str, phrase: Phrase, pcm: bytes) -> None:
        lag = max(0.0, time.monotonic() - (phrase.source_end or phrase.started))
        data = encode(pcm=base64.b64encode(pcm).decode("ascii"), lag=round(lag, 2))
        self._send(data, language, started=phrase.started)

    def _send(
        self, data: bytes, language: str | None = None, *, started: float | None = None
    ) -> None:
        for queue, client in list(self._clients.items()):
            if client.audio != (started is not None):
                continue
            if started is not None and client.joined > started:
                continue
            if language is not None and language != client.language:
                continue
            if queue.full():
                # Let EventSource reconnect at the live position.
                self._clients.pop(queue)
                clear(queue)
                queue.put_nowait(None)
            else:
                queue.put_nowait(data)

    async def subscribe(self, request: web.Request) -> web.StreamResponse:
        response = web.StreamResponse(
            headers={"Content-Type": "text/event-stream", "Cache-Control": "no-store"}
        )
        await response.prepare(request)
        audio = request.match_info["kind"] == "speech"
        queue: Outbox = asyncio.Queue(maxsize=8 if audio else 64)
        self._clients[queue] = Subscriber(request.match_info["language"], audio, time.monotonic())
        queue.put_nowait(encode(ready=OUTPUT_RATE) if audio else self._status())
        try:
            while True:
                try:
                    async with asyncio.timeout(10):
                        data = await queue.get()
                except TimeoutError:
                    data = b": keepalive\n\n"
                if data is None:
                    break
                async with asyncio.timeout(5):
                    await response.write(data)
                del data
        except (ConnectionError, TimeoutError):
            pass
        finally:
            self._clients.pop(queue, None)
        return response


def encode(**fields: str | bool | float) -> bytes:
    return f"data: {json.dumps(fields)}\n\n".encode()


def attendee_url(host: str, port: int) -> str:
    ip = ip_address(host)
    authority = f"[{ip}]" if ip.version == 6 else str(ip)
    return f"http://{authority}:{port}/"


def attendee_app(feed: Captions) -> web.Application:
    app = web.Application()
    static = files("faithecho") / "static"

    async def join(request: web.Request) -> web.Response:
        # Use the actual interface and port, independent of Host and query parameters.
        if request.transport is None:
            raise web.HTTPServiceUnavailable()
        host, port = request.transport.get_extra_info("sockname")[:2]
        address = attendee_url(host, port)
        template = (static / "join.html").read_text(encoding="utf-8")
        page = template.format(
            address=address,
            qr=segno.make_qr(address).png_data_uri(scale=12),
            preview="" if ip_address(host).is_loopback else "hidden",
        )
        return web.Response(
            text=page, content_type="text/html", headers={"Cache-Control": "no-store"}
        )

    async def asset(request: web.Request) -> web.Response:
        name = request.path.lstrip("/") or "index.html"
        if name == "compare":
            name = "compare.html"
        mime = {"html": "text/html", "css": "text/css", "js": "text/javascript"}
        return web.Response(
            body=(static / name).read_bytes(),
            content_type=mime[name.split(".")[-1]],
            headers={"Cache-Control": "no-store"},
        )

    for path in (
        "/",
        "/style.css",
        "/app.js",
        "/playback.js",
        "/compare",
        "/compare.css",
        "/compare.js",
        "/english.js",
    ):
        app.router.add_get(path, asset)
    app.router.add_get("/join", join)
    app.router.add_get("/{kind:events|speech}/{language:en|fr}", feed.subscribe)
    return app
