# FaithEcho

**Status** — MVP baseline. Track implementation in the [backlog](docs/backlog.md).

## Purpose

Help people follow a Swedish church service in English or French on their own
phones. The primary audience is regular attendees who are still learning
Swedish. International visitors should be able to join just as easily.

The first trial runs on one computer and its local network. A prerecorded
Swedish service played over RTMP stands in for a live church audio feed.
The local test source pushes audio to FaithEcho on the same computer.
It can play a local file or capture audio from a single Chrome tab.
For tab rehearsals the operator selects the tab and explicitly shares
its audio. Keep playback audible locally, send only audio, and stop the
push when the operator stops capture or Chrome ends sharing.
The church's actual audio setup and feed direction remain open.

## Attendee experience

1. Connect to the same local network as the host and scan a QR code.
2. Open the mobile web page without installing an app or creating an account.
3. Choose English or French and read live captions. Optionally show the
   corresponding Swedish text alongside the translation.
4. Start translated speech with a tap and listen through headphones, with
   captions still available. Stop listening without interrupting other users.

Attendees joining mid-service start at the current live position for both
captions and audio. They receive no caption history or queued speech from
before they joined.

When an attendee switches languages or their device reconnects to FaithEcho,
stop any current playback and discard that device's queued audio. Resume
captions and audio at the live position in the selected language. Other
attendees continue uninterrupted.

Language, Swedish caption visibility and playback controls are independent
for each attendee. The page shows whether the service is connected, waiting
for audio or interrupted.

## Operator experience and processing

The person running the YouTube livestream manages the separate RTMP audio
feed. Once FaithEcho is running, starting the feed starts translation
automatically. No routine translation controls or separate operator are required.

If the RTMP feed disconnects, show attendees an interruption message and
keep the session open for two minutes. If the feed returns before the timeout,
clear the message and resume translation in the same session automatically.
After two minutes without a connection, end the session automatically.
A later connection starts a new session.

- Recognise Swedish speech, including sermons, prayers, readings, announcements
  and testimonies. Keep processing during music and singing. Occasional
  transcription errors during music are acceptable for this trial.
- Use external AI APIs for recognition, general-purpose translation and
  speech synthesis. Start without a glossary or church-specific instructions.
- Generate captions and speech continuously for both languages, even if no
  attendees are listening. Share each language's output across clients.
  Adding a listener must not trigger another set of AI requests.
- Display captions as soon as available, independently of speech playback.
  While a listener stays connected with audio enabled in the same language,
  play every segment in order at normal speed. Measure any growing delay.
  There is no separate audio latency target.
- An upstream RTMP interruption alone does not reset a listener's queue.
  Keep playing queued speech when the RTMP feed stops. If the feed returns
  during the two-minute window, append new speech in order. If the session
  times out, each listener's browser still plays the queue to completion.
- Keep original audio, transcripts, translations and generated speech in
  memory only. Clear server content and browser captions at session end.
  The browser keeps only unplayed audio until playback finishes, releasing
  each segment after it plays. Exclude content from logs and diagnostics.
  Separately assess external providers' handling and retention of submitted
  data before using live church audio.

## Local pilot

Before the group trial, reviewers can [compare English wording](docs/english-phrasing.md)
from one rehearsal feed. Keep the Swedish transcript, attendee captions
and speech unchanged during this comparison. Reviewers can hold the
display while the service continues. Let each reviewer rate a held English
passage or offline example and flag problems with the edits. Keep ratings
on that device and offer a download of counts only. Clear the review,
including held text and ratings, on exit, session expiry or connection loss.

Use a Swedish recording suitable for testing with external providers.
Run a 90–120 minute session with 5–10 simultaneous attendees. Cover both
languages and both reading and listening. Up to 30 attendees is a later
capacity target.

| What to check | How to evaluate it |
| --- | --- |
| Ease of use | Observe first-time users scanning the code, choosing a language, reading captions and starting audio. Record where they need help. |
| Joining mid-service | Join from a second phone while the first has speech queued. Verify that the new attendee starts live without earlier captions or audio and the first phone continues uninterrupted. |
| Switching languages | Switch from English to French mid-sentence with speech queued. Verify English playback stops immediately and French captions and speech start live. Repeat in the other direction. |
| Attendee reconnection | Disconnect one phone with speech queued, then reconnect it while the RTMP feed stays active. Verify it returns live without replaying old segments and a second phone continues uninterrupted. |
| Caption delay | Target 3–5 seconds or faster in both languages. Compare the source recording with what appears on each phone. |
| Speech playback | Check segment order and completeness during uninterrupted listening. Measure the delay near the start and end of the session. |
| Final speech | Stop the feed with more than two minutes of speech queued. Verify that playback continues past the timeout and every remaining segment plays once, in order. |
| Understanding | Ask English and French listeners to describe key points from a reading, sermon and announcement. Note confusing translations. |
| Continuous operation | Verify automatic start and stop, and check that speech after music appears in both languages without operator intervention. |
| RTMP interruption | Disconnect the feed for 90 seconds. Verify the message appears and translation resumes without reloading. Disconnect again for two minutes and verify the session ends and the next connection starts a new one. |
| AI cost | Target under 25 SEK for two hours of recognition, translation and speech in both languages combined. Calculate from aggregate usage and provider prices. |
| Data handling | Verify the server clears content at timeout, the browser clears queued audio as it plays, and no content appears in logs or persistent storage. |

**Proposed measurement method** — Mark the ends of selected spoken phrases
in the test recording. Measure from each phrase ending at the RTMP input to
the first readable translation of that phrase on a phone. Report median and
95th percentile delay for each language. Agree on a pass threshold after
the first measurements.

## Delivery approach

Use Python with `uv` and plain HTML, CSS and JavaScript. Keep the application
on the local computer and API credentials on the server. Defer cloud hosting,
multi-church support, native apps, accounts and archiving.

Keep this specification, [agent instructions](AGENTS.md), [architecture](docs/architecture.md)
and backlog current. Record consequential architecture decisions in `docs/adr/`.
Each backlog item should describe an observable outcome and the tests that
demonstrate it.

Work in small increments. Write a failing test, implement the simplest change
that passes, then refactor. Add unit, integration and browser tests as the
relevant behaviour is introduced. Use simulated providers and reusable test
fixtures by default. Run paid provider tests only when explicitly invoked.

### Proposed iteration order

1. **Test the biggest uncertainty.** Compare provider options for quality,
   latency, cost, data handling and integration effort. Estimate the two-hour
   cost before selecting a candidate. Try a short Swedish sample through
   captions and speech in both languages and measure time and usage.
2. **Follow a live feed.** Stream the recording over RTMP, start and stop
   automatically, and show translated captions on a phone over the LAN.
3. **Complete the attendee experience.** Add QR entry, optional paired Swedish
   text, shared audio with independent playback and connection feedback.
4. **Rehearse and improve quality.** Use browser tab capture (FE-11) to
   rehearse with varied service material. Evaluate and improve translation
   phrasing (FE-09) and speech rhythm (FE-10) before the group trial.
5. **Run the pilot.** Test the full duration with 5–10 attendees, review the
   results and prioritise the next changes based on what they experienced.

### Technical decisions

- Use [Soniox and Google Standard voices](docs/adr/0002-mvp-providers.md)
  as the baseline for the pre-pilot quality comparisons.
- Use a [local RTMP push](docs/adr/0003-local-rtmp-push.md) for the prerecorded
  test source, including [tab audio](docs/adr/0006-browser-capture.md).
