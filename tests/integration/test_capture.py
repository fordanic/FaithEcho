import asyncio
import shutil
import socket
from contextlib import aclosing

import pytest
from aiohttp import ClientSession, WSMsgType, WSServerHandshakeError
from aiohttp.test_utils import TestServer

from faithecho.capture import capture_app
from faithecho.rtmp import audio


def test_only_one_local_capture_and_no_cross_origin_push() -> None:
    async def scenario() -> None:
        async with TestServer(capture_app(19355)) as server, ClientSession() as client:
            url = server.make_url("/audio")
            origin = str(url.origin())
            async with client.get(server.make_url("/"), headers={"Host": "other.test"}) as page:
                assert page.status == 403
            for other in (None, "https://other.test", "http://127.0.0.1:999"):
                with pytest.raises(WSServerHandshakeError) as error:
                    await client.ws_connect(url, origin=other)
                assert error.value.status == 403
            async with client.ws_connect(url, origin=origin) as first:
                async with client.ws_connect(url, origin=origin) as second:
                    assert (await second.receive(timeout=2)).data == 4001
                await first.send_str("invalid")
                assert (await first.receive(timeout=2)).data == 1003
            async with client.ws_connect(url, origin=origin) as again:
                await again.send_bytes(bytes(1))
                assert (await again.receive(timeout=2)).data == 1003

    asyncio.run(scenario())


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="Capture test requires FFmpeg")
def test_capture_streams_pcm_before_stop_and_releases_rtmp() -> None:
    async def scenario() -> None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        async with TestServer(capture_app(port)) as server, ClientSession() as client:
            url = server.make_url("/audio")
            origin = str(url.origin())
            async with aclosing(audio(f"rtmp://127.0.0.1:{port}/live/service")) as frames:
                first = asyncio.create_task(anext(frames))
                async with client.ws_connect(url, origin=origin) as ws:
                    for _ in range(16):
                        await ws.send_bytes(bytes(2048))
                        await asyncio.sleep(0.064)
                    assert await ws.receive_str(timeout=3) == "live"
                    total = len(await asyncio.wait_for(first, 3))
                async for chunk in frames:
                    total += len(chunk)
                assert 16000 <= total // 2 <= 19000

            # With no listener, report failure instead of leaving capture running.
            async with client.ws_connect(url, origin=origin) as missing:
                for _ in range(12):
                    await missing.send_bytes(bytes(2048))
                closed = await missing.receive(timeout=5)
                assert closed.type == WSMsgType.CLOSE
                assert closed.data == 4002

    asyncio.run(asyncio.wait_for(scenario(), 15))
