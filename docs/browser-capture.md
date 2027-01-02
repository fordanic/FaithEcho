# Rehearse with a Chrome tab

Use desktop Chrome, FFmpeg and uv on the same computer. Chrome plays the
original and FaithEcho captures only the selected tab's audio. No download,
virtual audio device or recording is needed. The tab can include adverts
and other audio, so check the source and stop before unrelated content.

## Choose a receiver in terminal 1

For a **free local check**, count and discard decoded audio. This needs
no keys and produces no captions or speech.

```sh
uv run --locked python -m faithecho.rtmp
```

For **live captions and speech**, stop the counter first. Set the private
[keys](sample-trial.md#run-a-paid-trial) and use only audio cleared for
external processing. Substitute the host's address on a trusted LAN.
The default region is EU. Append `SONIOX_REGION=us` for a US project.

```sh
make sermon-server HOST=192.168.1.20
```

Open the printed `/join` link on the computer. Scan the code with the
phone, choose English or French and tap **Listen** or **Écouter** with
headphones connected. See the [phone guide](captions.md) for details.
Live processing can incur charges even during silence or without listeners.

## Start capture in terminal 2

Wait for the receiver to print `Waiting for rtmp://`. Run the following
from the repository root in place of `make sermon-stream`.

```sh
make browser-capture
```

1. Open a service in a separate Chrome tab. Pause at your starting point.
2. On the host, open [Share tab audio](http://127.0.0.1:8765/). Click
   **Start capture**. In the Chrome Tab list choose the service, enable
   **Share tab audio**, then click **Share**. Chrome requests video permission
   to select a tab. FaithEcho disables video and sends only audio.
3. Play the service. Check for **Streaming** and a moving audio meter.
   The original should be audible locally. The free receiver prints
   **Audio started**. The live receiver sends translated captions and
   speech to phones. Streaming confirms the local push only.
4. Click **Stop capture** or Chrome's **Stop sharing**. Pausing or reaching
   the end of a video can leave the audio stream open. The receiver reports
   an interruption and waits for another push. Start again to select a new
   tab. Use Ctrl+C in both terminals when done.

If the meter stays flat, unmute the tab, confirm playback and share again
with audio enabled. For a connection error, check that only one receiver
and one publisher are running. Set `CAPTURE_PORT=8766` if the capture page
port is busy. For a different RTMP port use the same `RTMP_PORT=19355`
with both Make commands, or `--port 19355` with the free receiver.
