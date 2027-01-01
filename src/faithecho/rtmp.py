"""Check local RTMP pushes without storing audio or contacting providers."""

import argparse
import asyncio
from collections.abc import AsyncGenerator
from contextlib import aclosing
from itertools import count

from .providers import INPUT_RATE
from .sessions import Sessions


async def audio(url: str) -> AsyncGenerator[bytes]:
    """Decode one RTMP push without keeping a recording."""
    # The publisher uses audio-only FLV. Limit probing to avoid buffering
    # several seconds before the first samples reach the pipe.
    source = ["-listen", "1", "-f", "flv", "-probesize", "32", "-analyzeduration", "1", "-i", url]
    output = ["-map", "0:a:0", "-ac", "1", "-ar", str(INPUT_RATE), "-f", "s16le", "pipe:1"]
    listener = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-nostdin",
        *source,
        *output,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        assert listener.stdout is not None
        print(f"Waiting for {url}", flush=True)
        while chunk := await listener.stdout.read(8192):
            yield chunk
    finally:
        if listener.returncode is None:
            listener.kill()
        await listener.wait()


async def receive(url: str, sessions: Sessions[int]) -> int:
    """Count decoded mono samples from one FFmpeg listener."""
    total = 0
    async with aclosing(audio(url)) as stream:
        async for chunk in stream:
            if total == 0:
                number = sessions.connect()
                print(f"Audio started. Session {number}", flush=True)
            total += len(chunk)
    if total:
        sessions.disconnect()
    return total // 2


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=1935)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port between 1 and 65535")
    url = f"rtmp://127.0.0.1:{args.port}/live/service"
    numbers = count(1)
    sessions = Sessions(lambda: next(numbers), lambda n: print(f"Session {n} ended", flush=True))
    try:
        while True:
            samples = await receive(url, sessions)
            if not samples:
                raise SystemExit("No audio received. Check the port and FFmpeg input format.")
            print(f"Session {sessions.current} interrupted. PCM samples: {samples}", flush=True)
    finally:
        sessions.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except FileNotFoundError:
        raise SystemExit("Install FFmpeg and put ffmpeg on PATH.") from None
