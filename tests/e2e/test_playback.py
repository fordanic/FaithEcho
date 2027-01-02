import asyncio

import pytest
from aiohttp.test_utils import TestServer
from playwright.async_api import Page, async_playwright, expect

from faithecho.captions import Captions, attendee_app

# Drive the end of each buffer explicitly to simulate a long playback backlog.
CONTROLLED_AUDIO = """
window.played = [];
window.stopped = [];
window.elapsed = 0;
performance.now = () => window.elapsed;
window.AudioContext = class {
    destination = {};
    resume() { return Promise.resolve(); }
    createBuffer(channels, length, rate) {
        const samples = new Float32Array(length);
        return {getChannelData: () => samples, duration: length / rate};
    }
    createBufferSource() {
        return {
            connect() {}, disconnect() {},
            start() {
                this.id = this.buffer.getChannelData(0)[0] * 32768;
                played.push(this.id);
                window.finish = () => this.onended();
            },
            stop() { stopped.push(this.id); }
        };
    }
};
"""


async def speak(language: str, text: str) -> bytes:
    return bytes([int(text.strip(". ")) if text.strip(". ").isdigit() else 0, 0])


async def played(page: Page, expected: list[int]) -> None:
    await page.wait_for_function("n => played.length >= n", arg=len(expected))
    assert await page.evaluate("played") == expected


def test_independent_ordered_playback_across_loss_timeout_switch_and_reconnect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        feed = Captions(speak=speak)
        feed.connect()
        async with TestServer(attendee_app(feed)) as server, async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                first, second = [await browser.new_page() for _ in range(2)]
                for page in [first, second]:
                    await page.add_init_script(CONTROLLED_AUDIO)
                    await page.goto(str(server.make_url("/")))
                    await expect(page.get_by_role("status")).to_have_text("Connected")
                feed.publish("en", "1.")
                await expect(first.get_by_role("log")).to_have_text("1.")
                assert await first.evaluate("played") == []
                await first.get_by_role("button", name="Listen").click(timeout=3000)
                await expect(first.get_by_text("Listening", exact=True)).to_be_visible()
                feed.publish("en", "2.")
                await played(first, [2])
                await second.get_by_role("button", name="Listen").click()
                await expect(second.get_by_text("Listening", exact=True)).to_be_visible()
                feed.publish("en", "3.")
                await played(second, [3])
                feed.disconnect()
                await expect(first.get_by_role("status")).to_have_text("Interrupted")
                await first.evaluate("finish()")
                await played(first, [2, 3])
                feed.connect()
                feed.publish("en", "4.")
                await expect(second.get_by_text("2 segments")).to_be_visible()
                await expect(first.get_by_text("2 segments")).to_be_visible()
                await first.get_by_role("button", name="Français").click()
                await expect(first.get_by_text("Écoute en cours")).to_be_visible()
                assert await first.evaluate("stopped") == [3]
                feed.publish("fr", "5.")
                await played(first, [2, 3, 5])
                feed.publish("fr", "6.")
                await expect(first.get_by_text("2 segments")).to_be_visible()
                # Disconnect only the English reader by overflowing its caption stream.
                for _ in range(100):
                    feed.publish("en", "", "Hej")
                await expect(second.get_by_role("status")).to_have_text("Reconnecting…")
                assert await second.evaluate("stopped") == [3]
                assert await first.evaluate("stopped") == [3]
                await expect(second.get_by_text("Listening", exact=True)).to_be_visible()
                feed.publish("en", "7.")
                await played(second, [3, 7])
                # Trigger the real expiry callback without a two-minute wall-clock wait.
                monkeypatch.setattr("faithecho.sessions.INTERRUPTION_SECONDS", 0)
                feed.disconnect()
                await expect(first.get_by_role("status")).to_have_text("En attente du son")
                await expect(first.get_by_role("log")).to_be_empty()
                await first.evaluate("elapsed = 121000; finish()")
                await played(first, [2, 3, 5, 6])
                await expect(first.locator("#lag")).to_contain_text("121 s")
                await first.evaluate("finish()")
                await expect(first.get_by_text("Écoute en cours")).to_be_visible()
                await second.get_by_role("button", name="Stop listening").click()
                assert await second.evaluate("stopped") == [3, 7]
                feed.connect()
                feed.publish("fr", "8.")
                feed.publish("en", "9.")
                await played(first, [2, 3, 5, 6, 8])
                await expect(second.get_by_role("log")).to_have_text("9.")
                assert await second.evaluate("played") == [3, 7]
            finally:
                feed.end()
                await browser.close()

    asyncio.run(scenario())


def test_listen_is_in_view_before_scrolling_on_phones() -> None:
    async def scenario() -> None:
        feed = Captions(speak=speak)
        async with TestServer(attendee_app(feed)) as server, async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                page = await browser.new_page(is_mobile=True, has_touch=True)
                await page.add_init_script(CONTROLLED_AUDIO)
                for width, height in [(320, 480), (390, 664), (844, 390)]:
                    await page.set_viewport_size({"width": width, "height": height})
                    await page.goto(str(server.make_url("/")))
                    listen = page.get_by_role("button", name="Listen")
                    await expect(listen).to_be_enabled()
                    # Check before tap, since Playwright scrolls offscreen targets into view.
                    await expect(listen).to_be_in_viewport(ratio=1, timeout=1000)
                    await page.get_by_role("button", name="Français").tap()
                    french = page.get_by_role("button", name="Écouter")
                    await expect(french).to_be_in_viewport(ratio=1, timeout=1000)
                    await french.tap()
                    await expect(page.locator("#audio-state")).to_have_text("Écoute en cours")
                    assert await page.evaluate(
                        "scrollY === 0 && document.body.scrollWidth <= innerWidth"
                    )
            finally:
                feed.end()
                await browser.close()

    asyncio.run(scenario())


def test_native_audio_plays_each_buffer_once_at_normal_speed() -> None:
    async def synthetic(language: str, text: str) -> bytes:
        # A marker followed by 100 ms of silence.
        return int(text.strip(". ")).to_bytes(2, "little", signed=True) + bytes(4798)

    async def scenario() -> None:
        feed = Captions(speak=synthetic)
        feed.connect()
        async with TestServer(attendee_app(feed)) as server, async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                page = await browser.new_page(viewport={"width": 320, "height": 640})
                await page.add_init_script("""
                    window.buffers = [];
                    const start = AudioBufferSourceNode.prototype.start;
                    AudioBufferSourceNode.prototype.start = function (...args) {
                        buffers.push([this.buffer.getChannelData(0)[0] * 32768,
                                      this.buffer.duration, this.playbackRate.value]);
                        start.apply(this, args);
                    };
                """)
                await page.goto(str(server.make_url("/")))
                await page.get_by_role("button", name="Listen").click()
                await expect(page.get_by_text("Listening", exact=True)).to_be_visible()
                for phrase in ("-10.", " 20.", " 30."):
                    feed.publish("en", phrase)
                await page.wait_for_function("buffers.length >= 3", timeout=5000)
                await expect(page.get_by_text("Listening", exact=True)).to_be_visible()
                assert await page.evaluate("buffers") == [[-10, 0.1, 1], [20, 0.1, 1], [30, 0.1, 1]]
                assert await page.evaluate("document.body.scrollWidth <= innerWidth")
            finally:
                feed.end()
                await browser.close()

    asyncio.run(scenario())


def test_offline_demo_only_uses_installed_voices() -> None:
    async def scenario() -> None:
        feed = Captions(demo=True)
        feed.connect()
        async with TestServer(attendee_app(feed)) as server, async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                page = await browser.new_page()
                await page.add_init_script("""
                    window.lines = [];
                    window.SpeechSynthesisUtterance = class {
                        constructor(text) { this.text = text; }
                    };
                    Object.defineProperty(window, 'speechSynthesis', {value: {
                        getVoices: () => [{lang: 'en-US', localService: false},
                                           {lang: 'fr-FR', localService: true}],
                        cancel() {},
                        speak(line) { lines.push([line.lang, line.text]); line.onend(); }
                    }});
                """)
                await page.goto(str(server.make_url("/")))
                await page.locator("#listen").click()
                await expect(page.locator("#audio-state")).to_have_text("Listening")
                feed.publish("en", "Welcome.")
                await expect(page.locator("#audio-state")).to_contain_text("Install an English")
                await page.get_by_role("button", name="Français").click()
                await page.locator("#listen").click()
                await expect(page.locator("#audio-state")).to_have_text("Écoute en cours")
                feed.publish("fr", "Bienvenue.")
                await page.wait_for_function("lines.length > 0", timeout=3000)
                assert await page.evaluate("lines") == [["fr-FR", "Bienvenue."]]
            finally:
                feed.end()
                await browser.close()

    asyncio.run(scenario())
