# 0001 — Run one local application with external AI services

**Status** — Accepted for the pilot

## Context

One operator already handles the livestream. The first pilot needs 5–10
attendees on the same network and a combined AI cost under 25 SEK per two
hours. A separate application install on every phone would complicate entry.

## Decision

Use a single Python application managed with uv. Serve plain HTML, CSS and
JavaScript to browsers. Call AI providers from the server and share each
language's output among attendees. Keep session content in memory.

## Consequences

The operator can run the pilot without a hosted deployment, database or
frontend build step. Internet access and provider availability are required.
AI costs depend on service content and duration. Phone count affects local
network usage. Validate the cost target and provider data handling before
committing to a provider. Revisit deployment if churches need remote access
or simultaneous independent services.
