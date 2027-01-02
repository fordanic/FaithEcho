import asyncio

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from playwright.async_api import async_playwright, expect

from faithecho import capture

# Fake only the user's tab selection. Real Web Audio generates and processes the signal.
PICKER = """
window.choice = "cancel";
navigator.mediaDevices.getDisplayMedia = async options => {
    window.options = options;
    if (choice === "cancel") throw new DOMException("cancelled", "NotAllowedError");
    const canvas = document.createElement("canvas");
    window.stream = canvas.captureStream();
    const [video] = stream.getVideoTracks();
    video.getSettings = () => ({displaySurface: choice === "screen" ? "monitor" : "browser"});
    if (choice !== "silent") {
        const context = new AudioContext();
        const source = context.createOscillator();
        const dest = context.createMediaStreamDestination();
        source.connect(dest);
        source.start();
        stream.addTrack(dest.stream.getAudioTracks()[0]);
    }
    return stream;
};
"""


def test_capture_requires_tab_audio_and_stops_on_both_controls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        ended = asyncio.Event()

        async def publish(ws: web.WebSocketResponse, port: int) -> None:
            assert port == 19355
            async for msg in ws:
                assert isinstance(msg.data, bytes) and len(msg.data) == 2048
                if any(msg.data):
                    await ws.send_str("live")
            ended.set()

        monkeypatch.setattr(capture, "publish", publish)
        async with TestServer(capture.capture_app(19355)) as server, async_playwright() as pw:
            browser = await pw.chromium.launch()
            try:
                page = await browser.new_page()
                await page.add_init_script(PICKER)
                await page.goto(str(server.make_url("/")))
                start = page.get_by_role("button", name="Start capture")
                stop = page.get_by_role("button", name="Stop capture")
                status = page.get_by_role("status")
                for choice, hint in [
                    ("cancel", "cancel"),
                    ("screen", "Chrome tab"),
                    ("silent", "tab audio"),
                ]:
                    await page.evaluate("choice = '" + choice + "'")
                    await start.click(timeout=3000)
                    await expect(status).to_contain_text(hint, ignore_case=True)
                    assert await page.evaluate(
                        "!window.stream || stream.getTracks().every(t => t.readyState === 'ended')"
                    )
                await page.evaluate("choice = 'tab'")
                for control in ("button", "browser"):
                    ended.clear()
                    await start.click(timeout=3000)
                    await expect(status).to_contain_text("Streaming")
                    assert await page.evaluate("options.audio.suppressLocalAudioPlayback === false")
                    assert await page.evaluate("!stream.getVideoTracks()[0].enabled")
                    if control == "button":
                        await stop.click()
                    else:
                        await page.evaluate(
                            "stream.getVideoTracks()[0].dispatchEvent(new Event('ended'))"
                        )
                    await asyncio.wait_for(ended.wait(), 3)
                    await expect(start).to_be_enabled()
                    assert await page.evaluate(
                        "stream.getTracks().every(t => t.readyState === 'ended')"
                    )
            finally:
                await browser.close()

    asyncio.run(scenario())
