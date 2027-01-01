# 0004 — Stream live captions with server-sent events

**Status** — Accepted for captions

## Context

Phones need current service status and incremental text for one language.
Attendees can switch languages or reconnect during a service. Earlier
captions must stay out of new subscriptions. One slow connection must
not block the translation streams.

## Decision

Use the browser's EventSource API and an aiohttp endpoint per language.
Each connection starts with current status. Send final translation deltas
as JSON with no event IDs, replay buffer or cache. Switching languages
closes the old connection. On stream loss, the browser clears its text
and reconnects at the live position. A feed interruption leaves the
browser connection and existing captions intact until session expiry.

Bound each subscriber's queue to 64 events and each write to five seconds.
Disconnect a slow reader so it can start live again. Clear pending events
and send waiting status when the session ends.

## Consequences

No client framework or browser credentials are needed. Each open page
holds one HTTP stream. Keepalives help detect lost connections. This
text channel can skip missed captions after a disconnect. Ordered audio
delivery will need its own playback and buffering decisions in FE-07.
