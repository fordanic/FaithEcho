# MVP backlog

Work from top to bottom. Check off an item when its acceptance criteria
are demonstrated. The [pilot checklist](../SPEC.md#local-pilot) defines the
full trial. Use FE-11 for rehearsals, then finish FE-09 and FE-10 before
inviting the FE-08 pilot group. Item IDs stay stable when priorities change.

## 1. Establish feasibility

- [x] **FE-01 — [Compare providers](provider-evaluation.md).** Document dated pricing, Swedish input,
  English and French output, streaming support and data retention for each
  candidate. Estimate both languages together for 120 minutes in SEK. Show
  assumptions for speech volume and currency conversion. Check the arithmetic
  with a worked example and identify any gap against the 25 SEK target.
- [x] **FE-02 — [Test a short sample](sample-trial.md).** Produce both translations and speech
  from a Swedish clip suitable for external processing. Verify with fakes
  that adding listeners leaves provider call counts unchanged and captions
  arrive before slow audio. In a separate opt-in trial, report usage, delay
  and listener feedback privately. [ADR 0002](adr/0002-mvp-providers.md)
  records the MVP provider decision. Assess both languages in the pilot.
- [x] **FE-03 — [Confirm RTMP direction](rtmp.md).** Push a local prerecorded
  stream to FaithEcho. Document the command, prerequisites and how to
  reproduce feed start and loss. Verify recovery with a second connection.
  [ADR 0003](adr/0003-local-rtmp-push.md) scopes this choice to the test source.

## 2. Follow the service

- [x] **FE-04 — [Automate sessions](rtmp.md#check-session-recovery).** Simulate
  feed loss with a controllable clock. At 90 seconds, reconnection keeps the
  session. At 120 seconds, the old session ends and releases its content.
  A later feed starts fresh.
- [x] **FE-05 — [Show live captions](captions.md).** Two browser sessions on the LAN can
  independently select English or French. A browser test with simulated
  input verifies new attendees start live and see connection status changes.
  Check that logs contain no transcript or audio.

## 3. Complete the attendee experience

- [x] **FE-06 — [Join by QR code](captions.md#display-the-qr-code).** Scan on
  a phone, choose a language without signing in and toggle matching Swedish
  text. A manual phone scan opened captions and allowed language selection.
  Two browser sessions verified independent Swedish visibility.
- [x] **FE-07 — [Listen independently](captions.md#check-independent-playback).**
  Verify audio starts on a tap, plays
  once in order and continues through RTMP loss and timeout. Test that
  reconnecting a phone or switching languages clears only that phone's queue.

## 4. Rehearse and improve quality

Use the [listener questionnaire](listener-questionnaire.md) for each
comparison and the FE-08 pilot. Questions 1–2 cover Swedish recognition,
3–6 cover translation, 7–9 cover speech and 10 covers listening comfort.

- [x] **FE-11 — [Capture Chrome tab audio](browser-capture.md).** Share
  one tab on the host without saving a recording. Keep local playback
  enabled and publish audio to the existing RTMP receiver. Verify a
  synthetic signal, missing audio, cancellation, stopping and restarting.
- [ ] **FE-09 — Evaluate translation phrasing.** Compare current captions
  with an alternative translation of the same Swedish text. Have English
  and French listeners assess naturalness, meaning, names and omissions.
  Apply the preferred improvements and verify the effect on caption delay
  and cost before the pilot.
  - [x] **FE-09a — [Compare English wording](english-phrasing.md).** Review
    filler and repetition edits alongside the existing English and Swedish
    from one stream. Include repeatable examples and keep attendee output
    unchanged during evaluation.
  - [ ] **FE-09b — Assess and apply the preferred wording.** Review edits
    with listeners, including missed restarts and lost emphasis. Evaluate
    broader idiomatic phrasing and French separately. Check meaning, delay
    and cost before adopting changes for captions and speech.
    - [x] [Rate English passages](english-phrasing.md#rate-a-passage) on
      the comparison page and download anonymous counts. Verify that
      revising a rating replaces it and session expiry clears the review.
- [ ] **FE-10 — Evaluate speech rhythm.** Hold text and voice constant and
  compare current phrase splitting with natural pause boundaries. Then
  compare voices with the same boundaries. Have listeners assess rhythm
  and clarity in both languages. Check playback delay and cost before
  changing the defaults. Verify the chosen changes in a rehearsal.

## 5. Evaluate the pilot

- [ ] **FE-08 — Run a full service.** After FE-09 and FE-10, complete the
  pilot checklist with 5–10 attendees over 90–120 minutes. Compare caption
  delay and projected two-hour costs with targets. Collect separate English
  and French listener assessments of comprehension and pronunciation.
  Report audio delay and usability issues without retaining session content.
