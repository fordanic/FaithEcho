"""Publish one Chrome tab's audio to the local rehearsal receiver."""

import argparse
import asyncio
import shutil
from collections.abc import Awaitable, Callable
from importlib.resources import files

from aiohttp import WSMsgType, web

from .providers import INPUT_RATE

# One 64 ms block of signed 16-bit mono samples from the audio worklet.
BLOCK_BYTES = 1024 * 2


async def progress(ws: web.WebSocketResponse, output: asyncio.StreamReader) -> None:
    """Confirm real output before telling the operator that streaming has started."""
    live = False
    async for line in output:
        if not live and line.startswith(b"out_time_us=") and not ws.closed:
            await ws.send_str("live")
            live = True
    if not ws.closed:
        await ws.close(code=4002)


async def publish(ws: web.WebSocketResponse, port: int) -> None:
    process = None
    monitor = None
    try:
        async for message in ws:
            if message.type != WSMsgType.BINARY or len(message.data) != BLOCK_BYTES:
                await ws.close(code=1003)
                break
            if process is None:
                # The browser already paces the audio. Keep probing and muxer buffering short.
                process = await asyncio.create_subprocess_exec(
                    "ffmpeg",
                    "-nostdin",
                    "-progress",
                    "pipe:1",
                    "-f",
                    "s16le",
                    "-ar",
                    str(INPUT_RATE),
                    "-ac",
                    "1",
                    "-probesize",
                    "32",
                    "-analyzeduration",
                    "1",
                    "-i",
                    "pipe:0",
                    "-c:a",
                    "aac",
                    "-flush_packets",
                    "1",
                    "-f",
                    "flv",
                    f"rtmp://127.0.0.1:{port}/live/service",
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                assert process.stdout is not None
                monitor = asyncio.create_task(progress(ws, process.stdout))
            assert process.stdin is not None
            process.stdin.write(message.data)
            async with asyncio.timeout(3):
                await process.stdin.drain()
    finally:
        if process is not None:
            assert process.stdin is not None
            process.stdin.close()
            try:
                await asyncio.wait_for(process.wait(), 2)
            except TimeoutError:
                process.kill()
                await process.wait()
            if monitor is not None:
                await monitor


def capture_app(rtmp_port: int) -> web.Application:
    active: web.WebSocketResponse | None = None
    static = files("faithecho") / "static"

    @web.middleware
    async def local_only(
        request: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]
    ) -> web.StreamResponse:
        if request.transport is None:
            raise web.HTTPForbidden()
        port = request.transport.get_extra_info("sockname")[1]
        if request.host != f"127.0.0.1:{port}":
            raise web.HTTPForbidden()
        return await handler(request)

    async def asset(request: web.Request) -> web.Response:
        name = request.path.lstrip("/") or "capture.html"
        mime = {"html": "text/html", "css": "text/css", "js": "text/javascript"}
        return web.Response(
            body=(static / name).read_bytes(),
            content_type=mime[name.split(".")[-1]],
            headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"},
        )

    async def receive(request: web.Request) -> web.WebSocketResponse:
        nonlocal active
        if request.headers.get("Origin") != f"http://{request.host}":
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(max_msg_size=BLOCK_BYTES + 1, receive_timeout=10, compress=False)
        await ws.prepare(request)
        if active is not None:
            await ws.close(code=4001)
            return ws
        active = ws
        try:
            await publish(ws, rtmp_port)
        except (OSError, TimeoutError):
            await ws.close(code=4002)
        finally:
            active = None
        return ws

    async def shutdown(app: web.Application) -> None:
        if active is not None:
            await active.close(code=1001)

    app = web.Application(middlewares=[local_only])
    app.on_shutdown.append(shutdown)
    for path in ("/", "/style.css", "/capture.css", "/capture.js", "/pcm.js"):
        app.router.add_get(path, asset)
    app.router.add_get("/audio", receive)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--rtmp-port", type=int, default=1935)
    args = parser.parse_args()
    if not all(1 <= port <= 65535 for port in (args.port, args.rtmp_port)):
        parser.error("Choose ports between 1 and 65535.")
    if args.port == args.rtmp_port:
        parser.error("Use separate capture and RTMP ports.")
    if not shutil.which("ffmpeg"):
        parser.error("Install FFmpeg and put it on PATH.")
    print(f"Open http://127.0.0.1:{args.port}/ in Chrome on this computer.", flush=True)
    web.run_app(
        capture_app(args.rtmp_port),
        host="127.0.0.1",
        port=args.port,
        access_log=None,
        print=None,
        shutdown_timeout=4,
    )


if __name__ == "__main__":
    main()
