import asyncio
from pathlib import Path

from aiohttp.test_utils import TestServer
from playwright.async_api import async_playwright, expect

from faithecho.captions import Captions, attendee_app


def test_rehearsal_compares_same_stream_without_changing_attendee_output() -> None:
    async def scenario() -> None:
        spoken: list[tuple[str, str]] = []

        async def speak(language: str, text: str) -> bytes:
            spoken.append((language, text))
            return bytes(4800)

        feed = Captions(speak=speak)
        feed.connect()
        feed.publish("en", "Earlier.", "Tidigare.")
        async with TestServer(attendee_app(feed)) as server, async_playwright() as pw:
            browser = await pw.chromium.launch()
            try:
                review = await browser.new_page()
                response = await review.goto(str(server.make_url("/compare")))
                assert response and response.status == 200
                assert response.headers["cache-control"] == "no-store"
                await expect(review.get_by_role("status")).to_have_text("Connected")
                phone = await browser.new_page(viewport={"width": 375, "height": 640})
                await phone.goto(str(server.make_url("/")))
                await expect(phone.get_by_role("status")).to_have_text("Connected")
                feed.publish("en", "", "Vi, öh, vi")
                swedish = review.locator("#swedish")
                await expect(swedish).to_have_text("Vi, öh, vi")
                feed.publish("en", "We, u")
                feed.publish("en", "hh, we need the")
                feed.publish("en", " the light.", " behöver ljuset.")
                feed.publish("fr", "Nous avons besoin de lumière.")
                original = "We, uhh, we need the the light."
                await expect(swedish).to_have_text("Vi, öh, vi behöver ljuset.")
                await expect(review.locator("#current")).to_have_text(original)
                await expect(review.locator("#candidate")).to_have_text("We need the light.")
                await expect(phone.get_by_role("log")).to_have_text(original, use_inner_text=True)
                assert [text for lang, text in spoken if lang == "en"] == ["Earlier.", original]
                assert [text for lang, text in spoken if lang == "fr"] == [
                    "Nous avons besoin de lumière."
                ]

                await review.get_by_role("button", name="Hold text").click()
                feed.publish("en", " <b>Peace</b>.", " Frid.")
                await expect(phone.get_by_role("log")).to_contain_text("<b>Peace</b>")
                await expect(review.locator("#current")).to_have_text(original)
                await review.get_by_role("button", name="Resume live").click()
                await expect(review.locator("#candidate")).to_contain_text("<b>Peace</b>")
                assert await review.locator("#candidate b").count() == 0
                # Retire the matching source and translation together, even
                # when the English window fills first.
                for _ in range(10):
                    feed.publish("en", " New words." * 25, " Nya ord.")
                await expect(review.locator("#current")).not_to_contain_text("Peace")
                await expect(swedish).not_to_contain_text("Frid")
                await expect(swedish).to_contain_text("Nya ord.")
                feed.disconnect()
                await expect(review.get_by_role("status")).to_have_text("Interrupted")
                await review.get_by_role("button", name="Hold text").click()
                feed.end()
                for selector in ("#swedish", "#current", "#candidate"):
                    await expect(review.locator(selector)).to_be_empty()
            finally:
                feed.end()
                await browser.close()

    asyncio.run(scenario())


def test_offline_review_uses_repeatable_examples_on_a_phone() -> None:
    async def scenario() -> None:
        async with (
            TestServer(attendee_app(Captions(demo=True))) as server,
            async_playwright() as pw,
        ):
            browser = await pw.chromium.launch()
            try:
                page = await browser.new_page(viewport={"width": 320, "height": 600})
                response = await page.goto(str(server.make_url("/compare")))
                assert response and response.status == 200
                await expect(page.get_by_role("status")).to_have_text("Offline examples")
                await expect(page.locator("#current")).to_contain_text("um")
                await expect(page.locator("#candidate")).not_to_contain_text("um")
                await page.get_by_label("Prefer candidate").check()
                totals = page.locator("#totals")
                await expect(totals).to_have_text("Current 0 · Candidate 1 · Tie 0")
                await page.get_by_label("Highlight edits").uncheck()
                await expect(page.locator("#current mark").first).to_have_css(
                    "background-color", "rgba(0, 0, 0, 0)"
                )
                await page.get_by_role("button", name="Next example").click()
                await expect(page.locator("#candidate")).to_contain_text("Holy, holy, holy")
                await expect(page.get_by_label("Prefer candidate")).not_to_be_checked()
                await page.get_by_label("Tie", exact=True).check()
                await page.get_by_role("button", name="Previous example").click()
                await expect(page.locator("#current")).to_contain_text("um")
                await expect(page.get_by_label("Prefer candidate")).to_be_checked()
                await page.get_by_label("Prefer current").check()
                await expect(totals).to_have_text("Current 1 · Candidate 0 · Tie 1")
                assert await page.evaluate("document.body.scrollWidth <= innerWidth")
                await page.reload()
                await expect(totals).to_have_text("Current 0 · Candidate 0 · Tie 0")
            finally:
                await browser.close()

    asyncio.run(scenario())


def test_rate_only_held_english_and_download_anonymous_counts(tmp_path: Path) -> None:
    async def scenario() -> None:
        feed = Captions()
        feed.connect()
        async with TestServer(attendee_app(feed)) as server, async_playwright() as pw:
            browser = await pw.chromium.launch()
            try:
                page = await browser.new_page()
                await page.goto(str(server.make_url("/compare")))
                await expect(page.get_by_role("status")).to_have_text("Connected")
                hold = page.get_by_role("button", name="Hold text")
                resume = page.get_by_role("button", name="Resume live")
                candidate = page.get_by_label("Prefer candidate")
                totals = page.locator("#totals")
                feed.publish("en", "", "Vi ber.")
                await hold.click()
                await expect(candidate).not_to_be_visible()
                await resume.click()
                feed.publish("en", "We we pray.")
                await expect(page.locator("#current")).to_have_text("We we pray.")
                await expect(candidate).not_to_be_visible()
                await hold.click()
                await candidate.check()
                await page.get_by_label("Lost emphasis").check()
                await resume.click()
                feed.publish("en", "", " Frid.")
                await expect(page.locator("#swedish")).to_contain_text("Frid.")
                await hold.click()
                await expect(candidate).to_be_checked()
                await expect(page.get_by_label("Lost emphasis")).to_be_checked()
                await page.get_by_label("Lost emphasis").uncheck()
                feed.publish("en", " Peace.")
                await page.get_by_label("Missed restart").check()
                await resume.click()
                await expect(page.locator("#current")).to_contain_text("Peace.")
                await hold.click()
                await expect(candidate).not_to_be_checked()
                await expect(page.get_by_label("Missed restart")).not_to_be_checked()
                await page.get_by_label("Prefer current").check()
                await page.get_by_label("Changed meaning").check()
                feed.disconnect()
                await expect(page.get_by_role("status")).to_have_text("Interrupted")
                await expect(totals).to_have_text("Current 1 · Candidate 1 · Tie 0")
                async with page.expect_download() as download:
                    await page.get_by_role("button", name="Download totals").click()
                path = tmp_path / "report.txt"
                await (await download.value).save_as(path)
                assert path.read_text().splitlines() == [
                    "FaithEcho · English rehearsal",
                    "Current 1 · Candidate 1 · Tie 0",
                    "Missed restart 1 · Lost emphasis 0 · Changed meaning 1",
                ]
                feed.end()
                await expect(page.get_by_role("status")).to_have_text("Waiting for audio")
                await expect(candidate).not_to_be_visible()
                await expect(totals).to_have_text("Current 0 · Candidate 0 · Tie 0")
                await expect(page.get_by_role("button", name="Download totals")).to_be_disabled()
                feed.connect()
                feed.publish("en", "Welcome.")
                await expect(page.locator("#current")).to_have_text("Welcome.")
                await hold.click()
                await expect(page.get_by_label("Changed meaning")).not_to_be_checked()
                await candidate.check()
                await page.evaluate("stream.dispatchEvent(new Event('error'))")
                await expect(page.locator("#current")).to_be_empty()
                await expect(totals).to_have_text("Current 0 · Candidate 0 · Tie 0")
                assert await page.evaluate("!localStorage.length && !sessionStorage.length")
            finally:
                feed.end()
                await browser.close()

    asyncio.run(scenario())
