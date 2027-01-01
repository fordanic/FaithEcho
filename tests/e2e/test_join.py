import asyncio

from aiohttp.test_utils import TestServer
from playwright.async_api import async_playwright, expect

from faithecho.captions import Captions, attendee_app


def test_join_and_show_swedish_independently() -> None:
    async def scenario() -> None:
        feed = Captions()
        feed.connect()
        async with TestServer(attendee_app(feed)) as server, async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                first = await browser.new_page(viewport={"width": 375, "height": 720})
                await first.goto(str(server.make_url("/join")))
                await expect(first.get_by_role("img")).to_be_visible()
                await first.get_by_role("link").click()
                await expect(first.get_by_role("status")).to_have_text("Connected")
                feed.publish("en", "Welcome.", "Välkommen.")
                await expect(first.get_by_role("log")).to_have_text("Welcome.", use_inner_text=True)
                second = await browser.new_page(viewport={"width": 320, "height": 640})
                await second.goto(str(server.make_url("/")))
                await second.get_by_role("button", name="Français").click()
                await expect(second.get_by_role("status")).to_have_text("En direct")
                toggle = second.get_by_role("checkbox", name="Afficher le suédois")
                await toggle.check()
                feed.publish("fr", "", "Tack")
                feed.publish("fr", "", " så mycket.")
                feed.publish("fr", "Merci")
                feed.publish("fr", " beaucoup.")
                feed.publish("en", " Thank you.", " Tack.")
                await expect(second.get_by_text("Tack så mycket.")).to_be_visible()
                await expect(second.get_by_text("Merci beaucoup.")).to_be_visible()
                await expect(first.get_by_role("checkbox", name="Show Swedish")).not_to_be_checked()
                await expect(first.get_by_text("Tack.")).to_be_hidden()
                await toggle.uncheck()
                await expect(second.get_by_text("Tack så mycket.")).to_be_hidden()
                await expect(second.get_by_text("Merci beaucoup.")).to_be_visible()
                await first.get_by_role("checkbox").check()
                await expect(first.get_by_text("Välkommen.")).to_be_visible()
                await expect(first.get_by_text("Tack.")).to_be_visible()
                await expect(second.get_by_role("checkbox")).not_to_be_checked()
                await second.get_by_role("button", name="English").click()
                await expect(second.get_by_role("status")).to_have_text("Connected")
                await second.get_by_role("checkbox").check()
                await expect(second.get_by_role("log")).to_be_empty()
                feed.publish("en", " Amen.", " Amen.")
                await expect(second.locator('[lang="sv"]')).to_have_text("Amen.")
                assert await second.evaluate("document.body.scrollWidth <= innerWidth")
                feed.end()
                await expect(first.get_by_role("log")).to_be_empty()
                await expect(second.get_by_role("log")).to_be_empty()
            finally:
                await browser.close()

    asyncio.run(scenario())
