"""Live-only caption subscriptions for the attendee page."""

import asyncio
import json
from importlib.resources import files
from ipaddress import ip_address

import segno
from aiohttp import web

from .sessions import Sessions

type Outbox = asyncio.Queue[bytes | None]


def clear(queue: Outbox) -> None:
    while not queue.empty():
        queue.get_nowait()


class Captions:
    def __init__(self, *, demo: bool = False) -> None:
        self._demo = demo
        self._clients: dict[Outbox, str] = {}
        self._sessions = Sessions(object, self._expired)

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

    def _expired(self, state: object) -> None:
        for queue in self._clients:
            clear(queue)
        self._send(self._status())

    def publish(self, language: str, text: str, swedish: str = "") -> None:
        if (text or swedish) and self._sessions.current is not None:
            data = encode(text=text, sv=swedish) if swedish else encode(text=text)
            self._send(data, language)

    def _send(self, data: bytes, language: str | None = None) -> None:
        for queue, selected in list(self._clients.items()):
            if language is not None and language != selected:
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
        queue: Outbox = asyncio.Queue(maxsize=64)
        self._clients[queue] = request.match_info["language"]
        queue.put_nowait(self._status())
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
        except (ConnectionError, TimeoutError):
            pass
        finally:
            self._clients.pop(queue, None)
        return response


def encode(**fields: str | bool) -> bytes:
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
        mime = {"index.html": "text/html", "style.css": "text/css", "app.js": "text/javascript"}
        return web.Response(
            body=(static / name).read_bytes(),
            content_type=mime[name],
            headers={"Cache-Control": "no-store"},
        )

    for path in ("/", "/style.css", "/app.js"):
        app.router.add_get(path, asset)
    app.router.add_get("/join", join)
    app.router.add_get("/events/{language:en|fr}", feed.subscribe)
    return app
