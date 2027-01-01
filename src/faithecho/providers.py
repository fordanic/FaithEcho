"""Server-side adapters for opt-in Soniox and Google processing."""

import asyncio
import base64
import io
import time
import wave
from collections.abc import AsyncIterator

import aiohttp

from .sample import Caption

SONIOX = {
    "eu": "wss://stt-rt.eu.soniox.com/transcribe-websocket",
    "us": "wss://stt-rt.soniox.com/transcribe-websocket",
}
GOOGLE = "https://texttospeech.googleapis.com/v1/text:synthesize"
VOICES = {"en": "en-US-Standard-A", "fr": "fr-FR-Standard-F"}
INPUT_RATE = 16_000
OUTPUT_RATE = 24_000


class ProviderError(RuntimeError):
    """Local diagnostic safe to show without raw provider messages."""


def soniox_error(code: object, reason: object) -> ProviderError:
    if code == 401:
        return ProviderError("Soniox 401. Check the key and its project region.")
    if code == 402:
        if reason == "organization_balance_exhausted":
            return ProviderError(
                "Soniox 402. Organisation balance exhausted. Add credit in the console."
            )
        return ProviderError("Soniox 402. Check project billing and usage limits.")
    if isinstance(code, int) and 400 <= code <= 599:
        return ProviderError(f"Soniox error {code}")
    return ProviderError("Soniox request failed.")


class Providers:
    def __init__(
        self, http: aiohttp.ClientSession, soniox: str, google: str, *, region: str = "eu"
    ) -> None:
        if region not in SONIOX:
            raise ValueError("Unsupported Soniox region")
        self.endpoint = SONIOX[region]
        self.http = http
        self.soniox = soniox
        self.google = google

    async def translate(
        self, language: str, pcm: bytes | AsyncIterator[bytes]
    ) -> AsyncIterator[Caption]:
        headers = {"Authorization": f"Bearer {self.soniox}"}
        async with self.http.ws_connect(self.endpoint, headers=headers) as ws:
            await ws.send_json(
                {
                    "model": "stt-rt-v6",
                    "audio_format": "pcm_s16le",
                    "sample_rate": INPUT_RATE,
                    "num_channels": 1,
                    "language_hints": ["sv"],
                    "translation": {"type": "one_way", "target_language": language},
                }
            )
            start = time.monotonic()

            async def send_audio() -> None:
                if isinstance(pcm, bytes):
                    chunk = INPUT_RATE * 2 // 10  # Pace prerecorded samples at 100 ms.
                    for pos in range(0, len(pcm), chunk):
                        data = pcm[pos : pos + chunk]
                        due = start + (pos + len(data)) / (INPUT_RATE * 2)
                        await asyncio.sleep(max(0, due - time.monotonic()))
                        await ws.send_bytes(data)
                else:
                    async for data in pcm:
                        await ws.send_bytes(data)
                await ws.send_str("")

            end = None
            async with asyncio.TaskGroup() as tasks:
                sender = tasks.create_task(send_audio())
                while True:
                    message = await ws.receive_json(timeout=30)
                    if "error_code" in message:
                        raise soniox_error(message["error_code"], message.get("error_type"))
                    original = translated = ""
                    for token in message.get("tokens", []):
                        if not token["is_final"] or token["text"] in ("<end>", "<fin>"):
                            continue
                        if token.get("translation_status") == "translation":
                            translated += token["text"]
                        else:
                            original += token["text"]
                            if "end_ms" in token:
                                end = start + token["end_ms"] / 1000
                    if original or translated:
                        yield Caption(original, translated, end)
                    if message.get("finished"):
                        if not sender.done():
                            raise ProviderError("Recognition ended before the feed stopped.")
                        break

    async def speak(self, language: str, text: str) -> bytes:
        voice = VOICES[language]
        async with self.http.post(
            GOOGLE,
            headers={"X-Goog-Api-Key": self.google},
            json={
                "input": {"text": text},
                "voice": {"name": voice, "languageCode": voice[:5]},
                "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": OUTPUT_RATE},
            },
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise ProviderError(f"Google speech HTTP {response.status}")
            wav = base64.b64decode((await response.json())["audioContent"], validate=True)
        with wave.open(io.BytesIO(wav), "rb") as audio:
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (
                1,
                2,
                OUTPUT_RATE,
            ):
                raise ValueError("Unexpected speech format")
            data = audio.readframes(audio.getnframes())
            if not data:
                raise ValueError("Empty speech")
            return data
