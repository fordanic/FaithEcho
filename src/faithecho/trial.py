"""Measure a timestamped Swedish sample without persisting provider output."""

import argparse
import asyncio
import html
import io
import json
import math
import os
import re
import secrets
import statistics
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path

import aiohttp
from aiohttp import web

from .providers import INPUT_RATE, OUTPUT_RATE, SONIOX, ProviderError, Providers
from .sample import Caption, Event, Speech, run_sample


def load_clip(audio: Path, text: Path, start: int, seconds: int) -> tuple[bytes, str]:
    if start < 0 or seconds <= 0:
        raise ValueError("Invalid clip range")
    with wave.open(str(audio), "rb") as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, INPUT_RATE):
            raise ValueError("Expected 16 kHz, 16-bit mono PCM WAV")
        if (start + seconds) * INPUT_RATE > wav.getnframes():
            raise ValueError("Excerpt extends past the recording")
        wav.setpos(start * INPUT_RATE)
        pcm = wav.readframes(seconds * INPUT_RATE)
        if len(pcm) != seconds * INPUT_RATE * 2:
            raise ValueError("Incomplete audio")

    sections = re.split(
        r"(?m)^\[(\d+):(\d\d)\s*[-–]\s*(\d+):(\d\d)\]",
        text.read_text(encoding="utf-8-sig"),
    )
    selected = []
    for i in range(1, len(sections), 5):
        a, b, c, d = map(int, sections[i : i + 4])
        left, right = a * 60 + b, c * 60 + d
        if start < right and left < start + seconds:
            if left < start or right > start + seconds:
                raise ValueError("Choose a clip that includes complete transcript sections")
            selected.append(sections[i + 4].strip())
    reference = "\n\n".join(selected)
    if not reference.strip():
        raise ValueError("No matching transcript sections")
    return pcm, reference


def word_error_rate(reference: str, observed: str) -> float:
    """Levenshtein edits per reference word, using one previous row."""
    expected = re.findall(r"\w+", reference.casefold())
    actual = re.findall(r"\w+", observed.casefold())
    if not expected:
        raise ValueError("Missing reference words")
    row = list(range(len(actual) + 1))
    for i, word in enumerate(expected, 1):
        previous, row = row, [i]
        for j, candidate in enumerate(actual, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (word != candidate)))
    return row[-1] / len(expected)


@dataclass
class Result:
    original: str = ""
    translation: str = ""
    audio: bytearray = field(default_factory=bytearray)
    captions: list[float] = field(default_factory=list)
    speech: list[float] = field(default_factory=list)
    requests: int = 0
    playback_end: float = 0.0
    last_playback_lag: float | None = None

    def add(self, event: Caption | Speech, now: float) -> None:
        if isinstance(event, Caption):
            self.original += event.original
            self.translation += event.translation
            if event.translation.strip() and event.source_end is not None:
                self.captions.append(now - event.source_end)
        else:
            self.audio.extend(event.pcm)
            self.requests += 1
            playback_start = max(now, self.playback_end)
            self.playback_end = playback_start + len(event.pcm) / (OUTPUT_RATE * 2)
            if event.source_end is not None:
                self.speech.append(now - event.source_end)
                self.last_playback_lag = round(playback_start - event.source_end, 3)

    def summary(self, reference: str) -> dict[str, float | None]:
        if not (self.original.strip() and self.translation.strip() and self.audio):
            raise ValueError("Incomplete provider output")
        delays = sorted(self.captions)
        return {
            "swedish_wer": round(word_error_rate(reference, self.original), 4),
            "source_chars": len(self.original),
            "translated_chars": len(self.translation),
            "caption_samples": len(delays),
            "caption_p50_s": round(statistics.median(delays), 3) if delays else None,
            "caption_p95_s": round(delays[math.ceil(0.95 * len(delays)) - 1], 3)
            if delays
            else None,
            "speech_requests": self.requests,
            "first_audio_lag_s": round(self.speech[0], 3) if self.speech else None,
            "last_audio_lag_s": round(self.speech[-1], 3) if self.speech else None,
            "last_playback_lag_s": self.last_playback_lag,
            "audio_s": round(len(self.audio) / (OUTPUT_RATE * 2), 3),
        }

    def wav(self) -> bytes:
        return encode_wav(self.audio, OUTPUT_RATE)


def encode_wav(pcm: bytes | bytearray, rate: int) -> bytes:
    stream = io.BytesIO()
    with wave.open(stream, "wb") as file:
        file.setparams((1, 2, rate, 0, "NONE", ""))
        file.writeframes(pcm)
    return stream.getvalue()


async def collect(pcm: bytes, *, region: str = "eu") -> dict[str, Result]:
    soniox = os.getenv("SONIOX_API_KEY", "").strip()
    google = os.getenv("GOOGLE_TTS_API_KEY", "").strip()
    if not (soniox and google):
        raise ValueError("Set SONIOX_API_KEY and GOOGLE_TTS_API_KEY before a live trial")
    results = {"en": Result(), "fr": Result()}

    def receive(update: Event) -> None:
        language, event = update
        results[language].add(event, time.monotonic())

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
        client = Providers(session, soniox, google, region=region)
        await run_sample(pcm, client.translate, client.speak, [receive])
    return results


def review_app(
    results: dict[str, Result], path: str, pcm: bytes, reference: str
) -> web.Application:
    app = web.Application()
    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}

    async def page(request: web.Request) -> web.Response:
        body = """<!doctype html><html lang="en"><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>FaithEcho sample</title><style>
        body{max-width:88rem;margin:2rem auto;padding:0 1rem;font:1.05rem/1.65 system-ui;
        color:#153f39;background:#f7f5ef}audio{display:block;width:100%}summary{cursor:pointer}
        h1,h2{font:normal 2.5rem/1.2 Georgia,serif;margin:0}h2{font-size:1.9rem;margin:.2rem 0 1rem}
        main{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1.25rem}
        section{background:white;border-top:4px solid #285f55;padding:0 1.2rem 1rem}
        section:first-child{border-color:#b66339}
        section p{white-space:pre-line;overflow-wrap:anywhere}
        header{position:sticky;top:0;background:white;padding:1rem 0 .5rem}
        small{font-weight:600;color:#526962}details{border-top:1px solid #cdd5cd;padding-top:1rem}
        @media(max-width:60rem){main{grid-template-columns:1fr}}
        </style><h1>FaithEcho sample</h1><p>Compare the original with each translation.
        Translated audio omits pauses between speech requests.</p><main>"""
        body += f"""<section><header><small>Original recording · Reference transcript</small>
        <h2>Swedish</h2><audio controls aria-label="Original Swedish" src="{path}/sv"></audio>
        </header><p lang="sv">{html.escape(reference)}</p></section>"""
        for language, name in (("en", "English"), ("fr", "French")):
            result = results[language]
            body += f"""<section><header><small>Translation · Synthesised speech</small>
            <h2>{name}</h2><audio controls aria-label="{name}" src="{path}/{language}"></audio>
            </header>
            <p lang="{language}">{html.escape(result.translation)}</p>
            <details><summary>Swedish recognised by Soniox</summary>
            <p lang="sv">{html.escape(result.original)}</p></details></section>"""
        body += """</main><script>
        const players = document.querySelectorAll("audio");
        for (const active of players) active.addEventListener("play", () => {
          for (const other of players) if (other !== active) other.pause();
        });
        </script></html>"""
        return web.Response(text=body, content_type="text/html", headers=headers)

    async def sound(request: web.Request) -> web.Response:
        language = request.match_info["lang"]
        wav = encode_wav(pcm, INPUT_RATE) if language == "sv" else results[language].wav()
        return web.Response(body=wav, content_type="audio/wav", headers=headers)

    app.router.add_get(path, page)
    app.router.add_get(path + "/{lang:sv|en|fr}", sound)
    return app


async def review(results: dict[str, Result], pcm: bytes, reference: str) -> None:
    """Serve the review from memory until the operator stops the process."""
    path = "/" + secrets.token_urlsafe(24)
    runner = web.AppRunner(review_app(results, path, pcm, reference), access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        url = f"http://127.0.0.1:{runner.addresses[0][1]}{path}"
        print(f"Review at {url} (press Ctrl+C to stop)", flush=True)
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--start", type=int, required=True, help="Offset in seconds")
    parser.add_argument("--seconds", type=int, required=True)
    parser.add_argument(
        "--soniox-region",
        choices=tuple(SONIOX),
        default="eu",
        help="Soniox project region for Swedish audio (default: eu)",
    )
    parser.add_argument(
        "--live", action="store_true", help="Send audio and translations to paid APIs"
    )
    parser.add_argument(
        "--review", action="store_true", help="Serve a local listening page until Ctrl+C"
    )
    args = parser.parse_args()
    pcm, reference = load_clip(args.audio, args.reference, args.start, args.seconds)
    print(f"Clip verified. {args.seconds} seconds, {len(reference.split())} reference words.")
    if not args.live:
        print("Offline only. No provider requests made.")
        return
    print(f"Soniox project region: {args.soniox_region}. Sending audio at playback speed.")
    results = await collect(pcm, region=args.soniox_region)
    print(
        json.dumps({lang: result.summary(reference) for lang, result in results.items()}, indent=2)
    )
    if args.review:
        await review(results, pcm, reference)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except Exception as error:
        # Never echo third-party payloads, private text or request headers.
        while isinstance(error, ExceptionGroup):
            error = error.exceptions[0]
        if isinstance(error, ProviderError):
            raise SystemExit(str(error)) from None
        if isinstance(error, aiohttp.WSServerHandshakeError):
            raise SystemExit(f"Soniox handshake HTTP {error.status}") from None
        if isinstance(error, ValueError) and str(error).startswith("Set SONIOX_API_KEY"):
            raise SystemExit(str(error)) from None
        raise SystemExit(
            f"Trial stopped ({type(error).__name__}). Check inputs and credentials."
        ) from None
