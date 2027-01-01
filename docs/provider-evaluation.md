# FE-01 · Live translation provider comparison

**1 January 2027 · Recommendation for the [FE-02 sample trial](backlog.md)**

Try **Soniox real-time translation with Google Cloud Standard voices** first.
It costs an estimated **12.39 SEK** for a two-hour service with 90 minutes of
speech. Even 120 minutes of speech comes to **15.72 SEK**. It is the only
option below the [25 SEK target](../SPEC.md#local-pilot) in all three scenarios
at full rates. It needs two provider accounts. No API calls or quality tests
were performed for this comparison. The subsequent
[MVP decision](adr/0002-mvp-providers.md) records the chosen approach.

## What a two-hour service could cost

Figures are SEK for both languages combined, rounded to the nearest öre.
The right column compares the 90-minute speech scenario with the target.

| Processing path | 60 min speech | 90 min speech | 120 min speech | At 90 min |
| --- | ---: | ---: | ---: | --- |
| Soniox captions + Google Standard speech | 9.06 | 12.39 | 15.72 | 12.61 under |
| Soniox captions + Soniox speech | 19.67 | 28.30 | 36.93 | 3.30 over |
| Google STT V2 + Cloud Translation NMT + Standard speech | 43.40 | 55.50 | 67.60 | 30.50 over |
| OpenAI Realtime Translate | 81.60 | 81.60 | 81.60 | 56.60 over |

### Assumptions

- One mono Swedish feed stays open for 120 minutes, including music. The
  columns vary how much text and speech it produces. One shared output per
  language serves all listeners. There is no cost multiplier for attendance.
- Model 50,000 Swedish characters per spoken hour including spaces. Assume
  the same in English and 55,000 in French. These are planning assumptions
  based on [Soniox's token examples](https://soniox.com/pricing), with 10%
  extra French text. Measure actual volumes, including any lyrics or spurious
  transcript, during testing.
- Use **10 SEK per USD** as a round planning rate, independent of the spot
  rate. Exclude VAT, card fees, retries, overlap, context prompts and other
  infrastructure. Count only final text once for synthesis. At 12 SEK per USD,
  the hybrid's continuous-speech estimate rises to 18.86 SEK.
- Compare recurring marginal charges without discounts or free allowances.
  Google's monthly allowances can materially change a small pilot. For
  example, with enough unused free characters for both NMT and Standard
  speech, the Google-only 90-minute case costs 19.20 SEK for recognition
  and the hybrid costs 6.09 SEK for Soniox.
  Four such services use 600,000 NMT characters, exceeding the monthly
  500,000-character allowance. Check the billing account before the trial.

## Worked example

For 90 spoken minutes, the Swedish transcript and English translation are
75,000 characters each. French is 82,500 characters. Two one-way translation
sessions each process all 120 minutes and produce their own Swedish text.

| Charge | Calculation | USD |
| --- | --- | ---: |
| Soniox audio input | 2 streams × 2 hours × 30,000 tokens/hour × $2 per million | 0.240 |
| Soniox transcript and translation output | (2 × 75,000 + 75,000 + 82,500) characters × 0.3 tokens/character × $4 per million | 0.369 |
| Google Standard synthesis | (75,000 + 82,500) characters × $4 per million | 0.630 |
| Total | $1.239 × 10 SEK/USD = **12.39 SEK** | 1.239 |

### Reproduce the comparison offline

Run this in a shell from the repository root. Each output row gives the speech
minutes followed by the four options in table order. Change `sek_per_usd` or
the character rates to explore other assumptions.

```sh
uv run --locked python - <<'PY'
from decimal import Decimal, ROUND_HALF_UP

sek_per_usd = 10
stream_minutes = 120
for minutes in (60, 90, 120):
    sv, en, fr = (rate * minutes // 60 for rate in (50_000, 50_000, 55_000))
    # Calculate in millionths of a dollar. Each Soniox stream returns Swedish.
    audio_tokens = 2 * stream_minutes * 500
    text_tokens = (2 * sv + en + fr) * 3 // 10
    captions = audio_tokens * 2 + text_tokens * 4
    google_voice = (en + fr) * 4
    voice_tokens = (en + fr) * 3 // 10
    soniox_voice = voice_tokens * 4 + 2 * voice_tokens * Decimal("21.50")
    costs = (
        captions + google_voice,
        captions + soniox_voice,
        stream_minutes * 16_000 + 2 * sv * 20 + google_voice,
        2 * stream_minutes * 34_000,
    )
    sek = [Decimal(cost) * sek_per_usd / 1_000_000 for cost in costs]
    print(minutes, *(v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) for v in sek))
PY
```

## Capabilities, prices and content handling

### Soniox

[Real-time translation](https://docs.soniox.com/translation/stt-translation/rt-translation)
with `stt-rt-v6` can emit interim and final tokens. Its
[language list](https://docs.soniox.com/stt/concepts/supported-languages)
includes Swedish, English and French. Send the same feed to two one-way
WebSockets, one per target. The [published limits](https://docs.soniox.com/stt/rt/limits-and-quotas)
of ten concurrent streams and 300 minutes per stream cover the pilot.
Pair each translation with the Swedish text from its own stream. Check for
differences between the two transcriptions. Synthesise final phrases only.

[Token pricing](https://soniox.com/pricing) is $2 per million real-time
input audio tokens and $4 per million returned text tokens. Use 30,000 audio
tokens per hour and 0.3 text tokens per character. The single-provider
alternative uses [streaming English and French speech](https://docs.soniox.com/tts/concepts/supported-languages)
at $4 per million input text tokens and $21.50 per million generated audio
tokens. Estimate two audio tokens per input text token. It reduces integration
work but exceeds the budget in the two higher-volume scenarios.

Soniox documents [zero content retention for real-time STT](https://docs.soniox.com/security-and-privacy)
by default, with usage metadata logged. Choose an [EU project and endpoint](https://docs.soniox.com/data-residency).
Confirm the treatment of translated output and separate TTS requests before
using live church material. The explicit STT guarantee alone cannot establish
retention for every service.

### Google Cloud

- [Standard voices](https://docs.cloud.google.com/text-to-speech/docs/list-voices-and-types)
  include `en-US-Standard-A` and `fr-FR-Standard-F`. [Synthesis](https://cloud.google.com/text-to-speech/pricing)
  costs $4 per million characters after the monthly 4 million free characters.
  Use one request per final phrase. Standard voices are outside the
  [bidirectional streaming list](https://docs.cloud.google.com/text-to-speech/docs/create-audio-text-streaming).
  Send captions immediately while audio is generated. Google says it
  [does not log TTS text or audio](https://docs.cloud.google.com/text-to-speech/docs/data-logging).
- For an all-Google pipeline, [Swedish STT V2](https://docs.cloud.google.com/speech-to-text/docs/speech-to-text-supported-languages)
  supports `sv-SE` in the EU. [Standard recognition](https://cloud.google.com/speech-to-text/pricing)
  is $0.016 per minute. A [five-minute stream limit](https://docs.cloud.google.com/speech-to-text/docs/quotas)
  requires rollover and duplicate handling. Keep logging opt-in disabled.
  Google describes [in-memory streaming processing](https://docs.cloud.google.com/speech-to-text/docs/v1/data-usage-faq)
  with temporary metadata logs. Confirm the V2 project settings before use.
- Translate complete phrases using [Cloud Translation](https://docs.cloud.google.com/translate/docs/languages)
  from `sv` to `en` and `fr`. [NMT pricing](https://cloud.google.com/translate/pricing)
  counts source characters once per target at $20 per million after the
  monthly credit. Google describes [brief in-memory processing](https://docs.cloud.google.com/translate/data-usage).

### OpenAI

[Realtime Translate](https://developers.openai.com/api/docs/guides/realtime-translation)
streams audio and transcript deltas. [Swedish input and both targets](https://developers.openai.com/cookbook/examples/voice_solutions/realtime_translation_guide/readme)
are supported. Budget for two simultaneous sessions, each billed for 120
minutes at [$0.034 per minute](https://developers.openai.com/api/docs/models/gpt-realtime-translate).
This already exceeds the target before any separate source transcription
charge. The integrated path avoids a separate voice integration.
[Realtime data controls](https://developers.openai.com/api/docs/guides/your-data)
list up to 30 days of abuse monitoring by default, subject to exceptions.
Verify endpoint-specific retention before transmitting church audio.

## What would change the recommendation?

In FE-02, use a Swedish clip cleared for external processing. Include names,
scripture references, a pause and a transition out of music. Ask English and
French listeners to check meaning, omissions and voice clarity. Measure time
from phrase end to readable caption for both languages, then time to first
audio and accumulated delay. Compare actual token and character counts with
this estimate. A short sample can flag problems but cannot establish full
service reliability or phone latency. Revisit the choice if either language
misses the 3–5 second caption target, the voices are unclear, retention is
unsuitable or projected cost reaches 25 SEK.
