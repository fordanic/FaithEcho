# FE-03 and FE-04 · Check local RTMP pushes and session recovery

Run both terminals on the same computer from the repository root.
Install uv and FFmpeg with native RTMP listen support, FLV, AAC encoding
and decoding, and the `lavfi` input for the synthetic example. Check that
`ffmpeg -hide_banner -h protocol=rtmp` lists `-listen`. Port 1935 must
be free. To use another port, add `--port 19355` to the receiver command
and change the publisher URL to match.

## Start the receiver

In the first terminal, run the following command and leave it running.

```sh
uv run --locked python -m faithecho.rtmp
```

Wait for `Waiting for rtmp://127.0.0.1:1935/live/service`. The receiver
counts decoded samples and discards the audio. It needs no credentials,
calls no providers and runs independently of the web preview.

## Publish twice

In the second terminal, create an eight-second recording of quiet noise
once. This file is the only recording the example writes.

```sh
mkdir -p local
ffmpeg -n -v error -f lavfi -i "anoisesrc=duration=8:amplitude=0.02" local/rtmp-test.wav
```

Play it at normal speed. To use a local Swedish recording, replace the
input path with its path under `local/`.

```sh
ffmpeg -v error -re -i local/rtmp-test.wav -vn -c:a aac -f flv rtmp://127.0.0.1:1935/live/service
```

1. Look for `Audio started. Session 1` in the first terminal while the file plays.
   Press Ctrl+C in the **publisher** terminal to cut the feed short.
2. The receiver prints `Session 1 interrupted` with a sample count and waits again.
   Run the same publisher command a second time. If the connection is
   refused during listener startup, retry once the port is available.
3. Let playback finish. Expect the same session number, with about 128,000
   samples for the complete example. AAC padding can add a few samples.

## Check session recovery

The receiver resumes the same session if decoded audio returns before
120 seconds have elapsed. Each new interruption gets a full two
minutes. At 120 seconds the receiver prints `Session 1 ended` automatically
and keeps listening. The next push starts session 2. Press Ctrl+C to
stop the receiver and end any open session.

Run both checks without waiting two minutes. The [unit tests](../tests/unit/test_sessions.py)
advance the clock to verify recovery, expiry and release of synthetic
captions and speech. The [integration test](../tests/integration/test_rtmp.py)
sends two one-second recordings to the same receiver on a temporary
loopback port and verifies that both share one session.

```sh
uv run --locked pytest tests/unit/test_sessions.py tests/integration/test_rtmp.py
```

## Observed result

On macOS with FFmpeg 7.1.1, the interrupted push delivered 117,760 samples.
The next connection delivered 128,341 samples and the receiver returned
to waiting. Both used the same Python process. This checks a closed
connection. A stalled connection and the church's actual feed are outside
this check.
