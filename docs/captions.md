# Join, read and listen on two phones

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
5. Connect headphones and tap **Listen** or **Écouter**. The offline
   sample reads future scripted lines using a locally installed voice
   in the chosen language. If no such voice is available, captions
   continue. The sample does not test the live voices or delay.
6. Stop the server with Ctrl+C. Restart it to test automatic reconnection.

## Use a Swedish recording with paid providers

Only use audio cleared for both external services. Set `SONIOX_API_KEY`
and `GOOGLE_TTS_API_KEY` in a private `.env` as described in the
[sample trial](sample-trial.md).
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

**Live mode incurs charges even with no attendees.** As soon as the push
starts, audio goes to two Soniox streams. Google synthesizes each English
and French phrase once. Adding listeners or toggling Swedish makes no
additional provider calls. The recognition streams may transcribe Swedish
differently.

## Check independent playback

1. Connect headphones. Tap **Listen** on one phone and let a few segments
   queue. Captions keep updating independently. The segment count includes
   the one playing. Start listening on the other phone. It should hear
   only phrases that begin after it subscribes.
2. Switch languages while the first phone is speaking. The old audio and
   captions should clear immediately on that phone alone. The new language
   starts live. Tap **Stop listening** to keep just the captions.
3. During a longer run, record the displayed delay near the start and end.
   At each playback start the estimate combines the server delay since
   the latest recognized source word and the wait in the browser queue.
   Without a source timestamp it starts at the first translated fragment.
   It excludes transport and headphone latency. Use the
   [pilot checks](../SPEC.md#local-pilot) for end-to-end measurements.
4. Stop the publisher with speech queued. Verify that audio continues
   and new speech follows in order if the publisher returns before the
   timeout. Repeat with over two minutes queued and let the session expire.
   Keep the server running and the browser connected until playback ends.

| What happens | What attendees see |
| --- | --- |
| Before the first audio | Waiting for audio |
| Audio arrives | Connected, followed by new captions in the selected language |
| Publisher stops | Interrupted, with existing text visible and queued speech still playing |
| Audio returns before 120 seconds | Connected, with new text and speech appended |
| No audio returns by the deadline | Waiting for audio, with captions cleared and queued speech playing to completion |
| A phone loses its web connection | Reconnecting, then live captions and speech with no replay |

An upstream feed interruption leaves the server running. If the receiver
exits on a setup or provider error, check the FFmpeg input, port, key and
region and restart the server. If synthesis fails for a phrase, the
listener sees a notice and later phrases continue. A repeated notice
is a reason to check Google credentials, billing and connectivity.

## Automated checks

After [installing Chromium](../README.md#development), run the tests with
synthetic audio, local provider responses and isolated browser contexts.

```sh
uv run --locked pytest tests/integration tests/e2e
```
