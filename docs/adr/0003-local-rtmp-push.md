# 0003 — Push prerecorded audio over RTMP on loopback

**Status** — Accepted for the local test source

## Context

We need to reproduce feed start, loss and recovery on one computer.
There is no existing stream URL to pull from in this setup. The church's
actual livestream equipment and network are still unknown.

## Decision

Run FFmpeg as a child of FaithEcho in RTMP listen mode on `127.0.0.1`.
A second FFmpeg process plays a file at normal speed and pushes audio-only
AAC in FLV. Decode to 16 kHz, signed 16-bit little-endian mono PCM, the
same format used for recognition. Start a fresh listener after each push.

## Consequences

The [local check](../rtmp.md) requires FFmpeg and no separate streaming
server. Only one publisher can send at a time. A new push may need to
retry while the listener restarts. A connection boundary gives us a signal
for session handling in FE-04. Revisit push versus pull when the church's
feed is known, especially if it already exposes a stream URL.
