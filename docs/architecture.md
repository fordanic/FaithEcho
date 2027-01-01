# Architecture

## Current scaffold

`make run` serves the static preview on this computer. The Python package
owns the frontend assets. It has no third-party runtime dependencies.

## Intended pilot

One Python application on the operator's computer coordinates a single
service. Phones on the local network connect to that application. The
computer needs internet access to call external AI providers.

```text
RTMP audio → Swedish speech recognition → Swedish transcript
                                           ├─ English captions → English speech
                                           └─ French captions  → French speech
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
Provider selection, RTMP push versus pull and browser transport remain open.
