# FE-05 and FE-06 · Join and follow captions on two phones

## Try a sample service

Start with `make run` for a loopback-only preview. To try two phones,
connect both to the computer's trusted local network. Replace the example
address with the computer's Wi-Fi or Ethernet IPv4 address.

```sh
uv run --locked python -m faithecho.live --host 192.168.1.20
```

## Display the QR code

On the computer, open the printed URL ending in `/join`, for example
`http://192.168.1.20:8000/join`. Keep that page visible while people join.
The QR code is generated locally and includes the current address and port.
If the address changes, restart with the new address and reopen the page.
The loopback preview at `127.0.0.1` only works on the host computer.

Allow inbound TCP port 8000 on that local network if needed. Anyone who
can reach this address can read the captions. The trial uses plain HTTP
without accounts. Keep it off public networks.

1. Scan the code with the first phone's camera and tap the link. If the
   camera cannot scan, enter the address beneath the code. No sign-in or
   app is needed. Leave English selected. The sample service cycles through
   scripted lines without using RTMP or contacting providers.
2. Scan on the second phone mid-service and select **Français**. Only new
   captions should appear. Turn on **Afficher le suédois** and verify that
   the Swedish original appears beneath the French translation. The first
   phone should still show English alone.
3. Switch **Show Swedish** on and off on the first phone. The translation
   stays in place and the second phone's preferences stay unchanged.
4. Adjust the text size with A− or A+. On longer streams, scroll up to
   pause automatic scrolling and use **Back to live** to follow again.
   Each page keeps a limited reading window in memory.
5. Stop the server with Ctrl+C. Restart it to test automatic reconnection.

## Use a Swedish recording with paid recognition

Only use audio cleared for external processing. Set `SONIOX_API_KEY` in
a private `.env` as described in the [sample trial](sample-trial.md).
Select the region matching the project. This command starts the web
server and a loopback FFmpeg listener in one process.

```sh
uv run --locked --env-file .env python -m faithecho.live \
  --live --soniox-region eu --host 192.168.1.20
```

Follow the [FFmpeg prerequisites](rtmp.md) and run the publisher in a
second terminal. Leave the separate RTMP check stopped so port 1935 is
available. Replace the filename with your local recording.

```sh
ffmpeg -v error -re -i local/clip.wav -vn -c:a aac -f flv rtmp://127.0.0.1:1935/live/service
```

Audio goes to two paid translation streams as soon as the push starts,
even with no attendees. Phones receive status, the selected translation
and its Swedish transcript. The Swedish switch controls visibility on
that phone. It makes no additional provider calls. The two recognition
streams may transcribe Swedish differently. This command does not
synthesize speech.

| What happens | What attendees see |
| --- | --- |
| Before the first audio | Waiting for audio |
| Audio arrives | Connected, followed by new captions in the selected language |
| Publisher stops | Interrupted, with existing text still visible |
| Audio returns before 120 seconds | Connected, with new text appended |
| No audio returns by the deadline | Waiting for audio, with captions cleared |
| A phone loses its web connection | Reconnecting, then current status and new text only |

An upstream feed interruption leaves the server running. If the receiver
exits on a setup or provider error, check the FFmpeg input, port, key and
region and restart the server.

## Automated checks

After [installing Chromium](../README.md#development), run the tests with
synthetic audio, local provider responses and isolated browser contexts.

```sh
uv run --locked pytest tests/integration/test_live.py tests/integration/test_qr.py tests/e2e
```
