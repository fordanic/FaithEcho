import asyncio
from importlib.resources import files

from playwright.async_api import async_playwright


def test_english_edits_are_conservative_and_repeatable() -> None:
    cases = {
        "Um, welcome.": "Welcome.",
        "Uhhh, um, we we pray.": "We pray.",
        "We, uhh, we need the the light.": "We need the light.",
        "Today we read, uh, we read from John 3:16.": "Today we read from John 3:16.",
        "I want, um, I want to share a story.": "I want to share a story.",
        "We need, um, we seek peace.": "We need, we seek peace.",
        "We need, um, we needn't worry.": "We need, we needn't worry.",
        "We pray we pray for peace.": None,
        "We um need a a moment.": "We need a moment.",
        "He was, erm, here.": "He was here.",
        "I I I believe.": "I believe.",
        "Oh, Lord, Lord! Holy, holy, holy.": None,
        "Very very good. No no no. Amen amen.": None,
        "She had had doubts. I know that that matters.": None,
        "Uh-oh. Uh-huh. The album is from Düsseldorf.": None,
        "I, I believe. We will, we will pray.": None,
        "I I’m ready. He hears us. John 3:16.": None,
        "We wept. We welcome all.": None,
        "We, um, we": "We",
        "Well, you know, like, so, actually.": None,
        "“Um” is a word. UH and UM.": None,
    }

    async def scenario() -> None:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            try:
                page = await browser.new_page()
                script = files("faithecho") / "static" / "english.js"
                await page.add_script_tag(content=script.read_text(encoding="utf-8"))
                for text, expected in cases.items():
                    result = await page.evaluate("s => editEnglish(s).text", text)
                    assert result == (expected or text)
                    assert await page.evaluate("s => editEnglish(s).text", result) == result
            finally:
                await browser.close()

    asyncio.run(scenario())
