# Architecture

## Current application

`make run` serves [sample captions](captions.md) on loopback. Live mode
decodes the local RTMP push and sends each PCM chunk to two shared
translation streams. Each new push opens a fresh pair of provider
connections. The attendee session spans brief feed interruptions.
The [caption transport](adr/0004-caption-streams.md) delivers status and
new translations with their Swedish source text without replay. The
browser groups consecutive Swedish fragments with the following
translation from the same stream. A new Swedish fragment after translated
text starts a new group. This preserves incoming text order without
waiting for a sentence boundary. Exact phrase alignment depends on how
the provider groups its updates. Hiding Swedish changes only the current
page. Session expiry, language changes and browser reconnection clear
both texts together.

The optional [English comparison](english-phrasing.md) uses the same
live-only English event stream as an attendee. The browser applies trial
edits to a bounded copy of the translated text. It never writes changes
back to the feed or synthesis queue. Holding the view freezes just the
rendered text. The page keeps aggregate counts and the current rating in
memory. Only a new English update makes the next hold a new rating. In
demo mode it closes the stream and keeps a separate rating for each fixed
example. The optional text download contains the review mode and counts.
No ratings go to the server. Leaving the page, session expiry or connection
loss clears the totals, selections and reading window.

Each live session owns one ordered synthesis queue per language.
Translation deltas reach captions immediately. The same phrase splitter
as the sample trial sends completed phrases to Google, including any
remaining text when a provider stream ends. The queues stay active
across brief RTMP interruptions. At timeout the server cancels unfinished
synthesis and releases pending text and audio.

A separate [speech stream](adr/0005-speech-playback.md) delivers new
segments to each listening browser. The browser keeps playing its queue
even after the caption session expires. The offline demo uses only
scripted lines and locally installed browser voices.

The host displays `/join` on the LAN. Segno generates the QR code in
memory from the serving socket's local address and port. The code links
to the attendee page and contains no credentials or session content.

The separate [sample trial](sample-trial.md) uses
aiohttp for provider connections and a loopback listening page that runs
until manually stopped. This applies only to sample review.
It reads a bounded WAV excerpt and sends it to two parallel Soniox sessions.
Each session yields Swedish text and one translation. A separate queue per
language keeps Google synthesis in order while captions continue to arrive.
These are the [MVP providers](adr/0002-mvp-providers.md).

The separate [RTMP check](rtmp.md) starts one FFmpeg listener per push
on loopback. It counts 16 kHz mono PCM samples and discards the audio.
The first decoded samples start or resume a session. When the pipe closes,
the receiver starts another listener and waits asynchronously so the
two-minute timer can run even if no publisher returns.

The [browser capture publisher](adr/0006-browser-capture.md) runs only
on the operator's loopback interface. A Chrome tab selected through the
sharing dialog supplies mono PCM via Web Audio and a same-origin WebSocket.
FFmpeg encodes this as the same audio-only RTMP stream as a file rehearsal.
The attendee server exposes no capture routes. Either publisher can feed
the local sample counter or the live server, one at a time.

`Sessions` owns the current state and calls its release function once at
timeout or shutdown. It uses the event loop's monotonic clock and checks
the deadline again on reconnect. A feed returning at exactly 120 seconds
starts a new session even if the timer callback has yet to run. The RTMP
check keeps only a session number and calls no providers.

## Intended pilot

One Python application on the operator's computer coordinates a single
service. Phones on the local network connect to that application. The
computer needs internet access to call external AI providers.

```text
RTMP audio ─┬─ Soniox → Swedish transcript + English captions → Google English speech
            └─ Soniox → Swedish transcript + French captions  → Google French speech
```

The server sends translated captions as soon as they are available, paired
with the matching Swedish text. It produces speech once per language and
shares that output with listeners. Each browser controls its own playback.
One slow listener must not hold up caption delivery or another listener.

## Interruption behaviour

| Event | Server | Listener |
| --- | --- | --- |
| RTMP stops | Start a two-minute timer. | Show interruption and continue queued speech. |
| RTMP resumes before timeout | Cancel timer and continue the session. | Clear interruption and append new speech. |
| Timer expires | Release session content. The next feed starts a new session. | Clear captions and finish queued speech, releasing each segment after playback. |
| Phone reconnects or changes language | Subscribe that phone at the live position. | Discard old speech and start live. |

## Data boundaries

Keep credentials on the server. Audio and text sent to providers leave the
local network. Review provider retention before processing live church audio.
Keep content in memory and exclude it from logs, persistent browser storage
and diagnostics. Measure durations, counts and usage without recording content.

The [first decision](adr/0001-local-service.md) sets the deployment model.
The [local RTMP decision](adr/0003-local-rtmp-push.md) covers the test source.
The church feed direction remains open.
