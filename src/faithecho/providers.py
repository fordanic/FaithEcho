"""Network adapters for the opt-in Soniox and Google sample trial."""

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

    async def translate(self, language: str, pcm: bytes) -> AsyncIterator[Caption]:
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
                chunk = INPUT_RATE * 2 // 10  # 100 ms of signed 16-bit mono audio
                for pos in range(0, len(pcm), chunk):
                    data = pcm[pos : pos + chunk]
                    due = start + (pos + len(data)) / (INPUT_RATE * 2)
                    await asyncio.sleep(max(0, due - time.monotonic()))
                    await ws.send_bytes(data)
                await ws.send_str("")

            end = None
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(send_audio())
                while True:
                    message = await ws.receive_json(timeout=30)
                    if "error_code" in message:
                        raise RuntimeError(f"Soniox error {message['error_code']}")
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
                raise RuntimeError(f"Google speech HTTP {response.status}")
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
