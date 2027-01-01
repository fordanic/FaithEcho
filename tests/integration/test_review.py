import asyncio
import io
import wave

import pytest
from aiohttp import ClientSession
from aiohttp.test_utils import TestServer

from faithecho.trial import Result, collect, review_app


def test_private_review_is_temporary_and_escapes_text() -> None:
    async def scenario() -> None:
        clips = {
            "en": Result(original="Recognised", translation="<sample>", audio=bytearray(b"en")),
            "fr": Result(translation="Bonsoir", audio=bytearray(b"fr")),
        }
        original = b"sv" * 16000
        app = review_app(clips, "/secret", original, "Första <ordet> & nästa")
        async with TestServer(app) as server, ClientSession() as client:
            async with client.get(server.make_url("/")) as response:
                assert response.status == 404
            async with client.get(server.make_url("/secret")) as response:
                assert response.headers["Cache-Control"] == "no-store"
                page = await response.text()
                assert "&lt;sample&gt;" in page and "Bonsoir" in page
                assert page.count("<audio ") == 3
                assert 'src="/secret/sv"' in page
                assert "Första &lt;ordet&gt; &amp; nästa" in page
                assert "Recognised" in page
            async with client.get(server.make_url("/secret/sv")) as response:
                assert response.headers["Cache-Control"] == "no-store"
                assert response.content_type == "audio/wav"
                with wave.open(io.BytesIO(await response.read()), "rb") as wav:
                    assert wav.getframerate() == 16000
                    assert wav.readframes(wav.getnframes()) == original
            for lang in clips:
                async with client.get(server.make_url(f"/secret/{lang}")) as response:
                    assert response.headers["Cache-Control"] == "no-store"
                    assert response.content_type == "audio/wav"
                    assert (await response.read()).endswith(lang.encode())

    asyncio.run(scenario())


@pytest.mark.parametrize("missing", ["SONIOX_API_KEY", "GOOGLE_TTS_API_KEY"])
def test_missing_key_stops_before_upload(monkeypatch: pytest.MonkeyPatch, missing: str) -> None:
    monkeypatch.setenv("SONIOX_API_KEY", "synthetic")
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "synthetic")
    monkeypatch.delenv(missing)
    with pytest.raises(ValueError, match="API_KEY"):
        asyncio.run(collect(b"synthetic"))
