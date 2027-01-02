"""Serve captions and speech. Only --live sends content to paid services."""

import argparse
import asyncio
import os
from collections.abc import AsyncIterator, Callable
from contextlib import aclosing

import aiohttp
from aiohttp import web

from .captions import Captions, attendee_app, attendee_url
from .providers import SONIOX, Providers
from .rtmp import audio
from .sample import Caption

type Translate = Callable[[str, AsyncIterator[bytes]], AsyncIterator[Caption]]


async def relay(feed: Captions, frames: AsyncIterator[bytes], translate: Translate) -> None:
    """Share one streaming translation per language across all subscribers."""
    inputs = {lang: asyncio.Queue[bytes | None](maxsize=32) for lang in ("en", "fr")}

    async def chunks(lang: str) -> AsyncIterator[bytes]:
        while (data := await inputs[lang].get()) is not None:
            yield data

    async def captions(lang: str) -> None:
        async for caption in translate(lang, chunks(lang)):
            feed.publish(lang, caption.translation, caption.original, caption.source_end)
        feed.flush(lang)

    first = await anext(frames, None)
    if not first:
        raise SystemExit("No audio received. Check the RTMP port and FFmpeg input format.")
    feed.connect()
    async with asyncio.TaskGroup() as tasks:
        for lang, queue in inputs.items():
            queue.put_nowait(first)
            tasks.create_task(captions(lang))
        del first
        try:
            async for data in frames:
                for queue in inputs.values():
                    await queue.put(data)
        finally:
            feed.disconnect()
        for queue in inputs.values():
            await queue.put(None)


async def demo(feed: Captions) -> None:
    lines = [
        (
            "Välkommen till vår söndagsgudstjänst.",
            "Welcome to our Sunday service.",
            "Bienvenue à notre culte du dimanche.",
        ),
        (
            "Vad fint att vi får samlas denna morgon.",
            " It’s good to be together this morning.",
            " Quel plaisir de nous retrouver ce matin.",
        ),
        (
            "Låt oss vara stilla en stund.",
            " Let’s take a moment to be still.",
            " Prenons un moment de silence.",
        ),
        (
            "Tänk på någon som tog sig tid för dig den här veckan.",
            " Think of someone who made time for you this week.",
            " Pensez à une personne qui vous a consacré du temps cette semaine.",
        ),
        (
            "Kanske var det en granne som stannade och lyssnade.",
            " Perhaps it was a neighbour who stopped to listen.",
            " Peut-être un voisin qui a pris le temps de vous écouter.",
        ),
        (
            "Hur kan vi visa någon annan samma omtanke i dag?",
            " How can we offer that same kindness to someone else today?",
            " Comment offrir cette même attention à quelqu’un aujourd’hui ?",
        ),
    ]
    while True:
        feed.connect()
        for swedish, english, french in lines:
            await asyncio.sleep(2)
            feed.publish("en", english, swedish)
            feed.publish("fr", french, swedish)
        await asyncio.sleep(3)
        feed.end()


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--live", action="store_true", help="Use paid recognition and speech")
    parser.add_argument("--rtmp-port", type=int, default=1935)
    parser.add_argument("--soniox-region", choices=tuple(SONIOX), default="eu")
    args = parser.parse_args()
    key = os.getenv("SONIOX_API_KEY", "").strip()
    google = os.getenv("GOOGLE_TTS_API_KEY", "").strip()
    if args.live and not (key and google):
        parser.error("Set SONIOX_API_KEY and GOOGLE_TTS_API_KEY for --live")
    if not 1 <= args.rtmp_port <= 65535:
        parser.error("Choose an RTMP port between 1 and 65535")

    if not args.live:
        await serve(args, Captions(demo=True))
        return
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        client = Providers(http, key, google, region=args.soniox_region)
        await serve(args, Captions(speak=client.speak), client.translate)


async def serve(
    args: argparse.Namespace, feed: Captions, translate: Translate | None = None
) -> None:
    runner = web.AppRunner(
        attendee_app(feed), access_log=None, handler_cancellation=True, shutdown_timeout=1
    )
    await runner.setup()
    try:
        await web.TCPSite(runner, args.host, args.port).start()
        address = attendee_url(*runner.addresses[0][:2])
        print(f"Open {address}", flush=True)
        print(f"Show the QR code at {address}join", flush=True)
        print(f"Compare English captions at {address}compare", flush=True)
        if translate is None:
            await demo(feed)
            return
        url = f"rtmp://127.0.0.1:{args.rtmp_port}/live/service"
        while True:
            async with aclosing(audio(url)) as frames:
                await relay(feed, frames, translate)
    finally:
        feed.end()
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except Exception as error:
        # Never include audio, credentials or provider payloads in diagnostics.
        raise SystemExit(f"Captions stopped ({type(error).__name__}). Check setup.") from None
