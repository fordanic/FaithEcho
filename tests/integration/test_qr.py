import asyncio

import segno
from aiohttp import ClientSession
from aiohttp.test_utils import TestServer

from faithecho.captions import Captions, attendee_app


def test_join_encodes_only_the_attendee_address() -> None:
    async def scenario() -> None:
        async with TestServer(attendee_app(Captions())) as server, ClientSession() as client:
            async with client.get(
                server.make_url("/join?ignored=private"), headers={"Host": "wrong.example"}
            ) as response:
                assert response.status == 200
                assert response.headers["Cache-Control"] == "no-store"
                page = await response.text()
                address = str(server.make_url("/"))
                assert f'href="{address}"' in page
                assert segno.make_qr(address).png_data_uri(scale=12) in page
                assert "wrong.example" not in page
                assert "private" not in page
                assert "Local preview" in page

    asyncio.run(scenario())
