# 0005 — Deliver shared speech to independent browser queues

**Status** — Accepted for the local pilot

## Context

Each attendee can start or stop audio while continuing to read. A blocked
synthesis call or a slow phone must leave captions available. Listeners
joining mid-service need a live start, even if a phrase is still being
synthesized when they join. Listeners already connected must finish their
queued speech through RTMP interruptions and session expiry.

## Decision

Keep the [caption connection](0004-caption-streams.md) open. On a tap,
start a second EventSource connection for speech in the selected language.
Use one synthesis worker per language per service session, including when
no listeners are present. Compare subscription time with the arrival of
the first translation fragment in each phrase using the server's monotonic
clock. Deliver a completed phrase only to listeners present at its start.

Encode each 24 kHz mono signed 16-bit PCM segment once as base64 for the
text stream. Bound each subscriber's server queue to eight events and
each write to five seconds. On overflow, close that stream so the browser
can reconnect live. Send no event IDs and keep no replay history.

Play one Web Audio buffer at normal speed and start the next when it ends.
Release each completed buffer. A stop, language change or browser connection
loss cancels current playback and drops pending audio on that phone. An
upstream interruption or session timeout leaves the browser queue intact.

## Consequences

Each listening phone uses two HTTP streams. Base64 adds about a third
to the PCM payload. Playback delay and device memory can grow when speech
outlasts the source. The UI shows estimated delay and segment count so the
pilot can measure that growth. A failed synthesis skips that segment and
shows a notice. A disconnected listener can miss segments. Test sustained
bandwidth, latency and mobile audio behavior in the pilot.
