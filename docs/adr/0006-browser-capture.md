# 0006 — Publish a selected Chrome tab through the local RTMP receiver

**Status** — Accepted for local rehearsals (FE-11)

## Context

The operator wants to rehearse with a service playing in Chrome without
saving a second copy, installing audio drivers or sending unrelated desktop
sound. The attendee page is served over LAN HTTP. Browser display capture
needs a trusted context and an explicit choice by the operator.

## Decision

Serve a separate page on 127.0.0.1. Request a Chrome tab with audio and
local playback enabled. Reject a screen, window or selection without audio.
Disable the video track and retain it only to detect when sharing ends.
An AudioWorklet sends 64 ms blocks of 16 kHz mono PCM over a same-origin
WebSocket to one local publisher. FFmpeg encodes AAC and pushes to the
[existing RTMP listener](0003-local-rtmp-push.md). No intermediate files,
source URLs or provider keys are needed by the capture page.

## Consequences

The operator must consent each time. The page accepts one publisher and
stops on loss of the tab, socket or receiver. Bounded buffers favour stopping
over accumulating old audio. Pausing video can still send silence and incur
charges. Either publisher can exercise the same session and provider path.
This adds a rehearsal input and leaves the church livestream setup open.
