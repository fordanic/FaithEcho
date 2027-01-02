# 0002 — Use Soniox and Google Standard voices for the end-to-end MVP

**Status** — Accepted as the baseline. The [backlog](../backlog.md) now
schedules FE-09 and FE-10 before the group pilot, superseding the timing
below. The provider selection is unchanged.

## Context

The [provider comparison](../provider-evaluation.md) identified a combination
within the planned budget for two languages. The [sample trial](../sample-trial.md)
provides a way to exercise that combination independently of RTMP and phones.
The next question is how well the complete service works for attendees.

## Decision

Use Soniox for Swedish recognition and one-way translation, with one stream
per target language. Pair each translation with its own Swedish transcript.
Send final phrases to Google Cloud Text-to-Speech using Standard voices.
Share each language's output across listeners and keep captions independent
of speech playback.

Keep the current providers and phrase handling through the end-to-end pilot.
Select the Soniox region explicitly for each deployment. Check content
handling and permission for the chosen services before using live church audio.

## Consequences

This keeps the processing path stable while we test RTMP ingestion, session
recovery, phone access and playback. The operator needs two provider accounts.
The two recognition streams can disagree. A short sample cannot establish
phone latency, sustained playback delay or comprehension in both languages.

Use the pilot to collect listener assessments in English and French. Then
compare translation phrasing and speech delivery independently in
[FE-09 and FE-10](../backlog.md). Revisit the providers if alternatives improve
comprehension or listening comfort within the cost and latency targets.
