import asyncio
import shutil
import signal
import socket
import sys
import wave
from pathlib import Path

import pytest


async def publish(clip: Path, url: str) -> None:
    # FFmpeg may still be binding its socket when we start the publisher.
    for _ in range(20):
        publisher = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-re",
            "-i",
            str(clip),
            "-c:a",
            "aac",
            "-f",
            "flv",
            url,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, errors = await publisher.communicate()
        finally:
            if publisher.returncode is None:
                publisher.kill()
                await publisher.wait()
        if publisher.returncode == 0:
            return
        if b"Connection refused" not in errors:
            pytest.fail("Could not publish synthetic audio")
        await asyncio.sleep(0.05)
    pytest.fail("Receiver did not accept a connection")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="RTMP test requires FFmpeg")
def test_receiver_reports_audio_and_loss_for_two_pushes(tmp_path: Path) -> None:
    clip = tmp_path / "synthetic.wav"
    with wave.open(str(clip), "wb") as wav:
        wav.setparams((2, 2, 44100, 0, "NONE", ""))
        wav.writeframes(bytes(44100 * 4))

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"rtmp://127.0.0.1:{port}/live/service"

    async def scenario() -> None:
        receiver = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "faithecho.rtmp",
            "--port",
            str(port),
            stdout=asyncio.subprocess.PIPE,
        )
        assert receiver.stdout is not None
        try:
            async with asyncio.timeout(15):
                waiting = f"Waiting for {url}\n".encode()
                assert await receiver.stdout.readline() == waiting
                for _ in range(2):
                    async with asyncio.TaskGroup() as tasks:
                        push = tasks.create_task(publish(clip, url))
                        assert await receiver.stdout.readline() == b"Audio started. Session 1\n"
                        assert not push.done(), "Audio should arrive before the publisher stops"
                    line = await receiver.stdout.readline()
                    # AAC encoding can add a small amount of padding.
                    assert line.startswith(b"Session 1 interrupted. PCM samples: ")
                    assert 15_000 <= int(line.split()[-1]) <= 17_000
                    assert await receiver.stdout.readline() == waiting
        finally:
            if receiver.returncode is None:
                receiver.send_signal(signal.SIGINT)
            await asyncio.wait_for(receiver.wait(), 5)
        assert receiver.returncode == 0
        assert await receiver.stdout.read() == b"Session 1 ended\n"

    asyncio.run(scenario())
