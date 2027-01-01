import asyncio

import pytest
from aiohttp.test_utils import TestServer
from playwright.async_api import async_playwright, expect

from faithecho.captions import Captions, attendee_app


def test_two_attendees_follow_live_without_history(caplog: pytest.LogCaptureFixture) -> None:
    async def scenario() -> None:
        feed = Captions()
        async with TestServer(attendee_app(feed)) as server, async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                url = str(server.make_url("/"))
                first = await browser.new_page(viewport={"width": 375, "height": 720})
                await first.goto(url)
                status = first.get_by_role("status")
                english = first.get_by_role("log")
                await expect(status).to_have_text("Waiting for audio")
                feed.connect()
                await expect(status).to_have_text("Connected")
                feed.publish("en", "Earlier words.")
                feed.publish("fr", "Avant.")
                await expect(english).to_have_text("Earlier words.")

                second = await browser.new_page(viewport={"width": 320, "height": 640})
                await second.goto(url)
                await second.get_by_role("button", name="Français").click()
                second_log = second.get_by_role("log")
                await expect(second.get_by_role("status")).to_have_text("En direct")
                await expect(second_log).to_be_empty()
                feed.publish("en", " Peace")
                feed.publish("en", " to you.")
                feed.publish("fr", "Paix <ici>.")
                await expect(second_log).to_have_text("Paix <ici>.")
                await expect(english).to_have_text("Earlier words. Peace to you.")
                assert await second.evaluate("document.body.scrollWidth <= innerWidth")
                size = "el => getComputedStyle(el).fontSize"
                original_size = await english.evaluate(size)
                await second.get_by_role("button", name="Agrandir le texte").click()
                assert await second_log.evaluate(size) != original_size
                assert await english.evaluate(size) == original_size

                feed.disconnect()
                await expect(status).to_have_text("Interrupted")
                await expect(second.get_by_role("status")).to_have_text("Interrompu")
                feed.connect()
                await expect(status).to_have_text("Connected")
                await expect(english).to_have_text("Earlier words. Peace to you.")
                await second.get_by_role("button", name="English").click()
                await expect(second.get_by_role("status")).to_have_text("Connected")
                await expect(second_log).to_be_empty()
                feed.publish("en", " Amen.")
                await expect(second_log).to_have_text("Amen.")
                await expect(english).to_have_text("Earlier words. Peace to you. Amen.")
                # Overrun the English queues to force EventSource to reconnect.
                for _ in range(100):
                    feed.publish("en", "Missed.")
                await expect(status).to_have_text("Reconnecting…")
                await expect(english).to_be_empty()
                await expect(status).to_have_text("Connected")
                await expect(english).to_be_empty()
                await expect(second.get_by_role("status")).to_have_text("Connected")
                feed.publish("en", " Reading." * 300)
                await expect(english).to_contain_text("Reading.")
                await expect(second_log).to_contain_text("Reading.")
                await english.evaluate("el => el.scrollTop = 0")
                back = first.get_by_role("button", name="Back to live")
                await back.click()
                await expect(back).to_be_hidden()
                feed.end()
                await expect(status).to_have_text("Waiting for audio")
                await expect(second_log).to_be_empty()
            finally:
                await browser.close()

    asyncio.run(scenario())
    assert "Earlier words" not in caplog.text
    assert "Paix" not in caplog.text
