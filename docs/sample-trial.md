# FE-02 · Swedish sample trial

The [provider comparison](provider-evaluation.md) proposed Soniox real-time
translation and Google Standard voices. Live measurements and listener
feedback are pending. Keep the provider decision open.

## Validate locally

Use a 16 kHz, 16-bit mono PCM WAV and a UTF-8 Swedish transcript. The
transcript should have headings such as `[00:00 – 00:25]`, each followed
by the words spoken during that interval. Both hyphens and en dashes work.
Keep both files in the ignored `local/` directory.

```sh
uv run --locked python -m faithecho.trial local/clip.wav local/reference.txt \
  --start 0 --seconds 120
```

Replace the example paths and choose a range in seconds that contains whole
transcript sections. Without `--live` the command only reads the local files
and reports the duration and word count.

## Run a paid trial

Use a sample cleared for both external services. Create a private `.env`
using the variable names in [the example](../.env.example). Keep existing
keys intact. Never paste secrets into a command, commit or issue.

- Set `SONIOX_API_KEY` for a [regional Soniox project](https://docs.soniox.com/data-residency).
  The default is EU. A key from another region can return HTTP 401.
  Only add `--soniox-region us` for a US project if the recording is cleared
  for processing in the US. The trial never switches regions automatically.
  Two [one-way translation streams](https://docs.soniox.com/translation/stt-translation/rt-translation)
  receive the same Swedish audio at playback speed.
- Set `GOOGLE_TTS_API_KEY` for a billing-enabled Google project. Enable
  [Cloud Text-to-Speech](https://console.cloud.google.com/apis/library/texttospeech.googleapis.com)
  and restrict the [API key](https://console.cloud.google.com/apis/credentials)
  to that API. Google receives final English and French phrases for synthesis.
  The reference transcript stays local.

```sh
uv run --locked --env-file .env python -m faithecho.trial local/clip.wav local/reference.txt \
  --start 0 --seconds 120 --live --review
```

The command runs two translation sessions and synthesises each language
once, independent of listener count. Each rerun can incur charges.
After processing, open the printed loopback URL on this computer. The optional
`--review` page serves the original Swedish excerpt and matching reference
transcript alongside both translations and their synthesised audio. Expand
the Swedish recognition under each translation to compare it with the
reference. Starting one player pauses the others. The server keeps all
three tracks and the text in memory until you stop it. Closing the browser
tab leaves the server running. Press Ctrl+C in the terminal running the
trial to release the server's copy, then close any open review tabs.
The program writes no audio or transcript files.

## Interpret the results

The CLI reports aggregate figures separately for English and French.

- **Swedish word error rate** compares each stream's Swedish transcript
  with the reference, ignoring case and punctuation. A value of 0.1 means
  ten edits per hundred reference words. Reference errors affect the result.
  This score says nothing about the meaning of either translation.
- **Caption p50 and p95** measure final translated text arrival relative to
  the latest final Swedish word timestamp. [Translated tokens have no source
  timestamp](https://docs.soniox.com/translation/stt-translation/rt-translation).
  This approximation can understate lag when recognition runs ahead.
  Validate the 3–5 second target separately on a phone with marked phrases.
- **Audio lag** estimates when the first and last synthesised phrases become
  available. The final playback estimate adds time waiting behind earlier
  speech at normal speed. The listening page concatenates audio for review.
  It does not reproduce live network delays.
- **Usage** includes text lengths, synthesis requests and generated seconds.
  Compare these with provider billing for the trial interval. Record the
  billable token and character totals and project costs for 120 minutes
  using the same exchange assumption as FE-01. Note any free allowances.

## Acceptance evidence

Local simulations cover one and ten listeners with the same provider call
counts, captions during delayed synthesis, final text at stream end, ordered
audio and access to both voices on the review page. Run `make check` to
repeat these checks without a recording, keys or paid requests.

For the live trial, record aggregate timing and usage, then ask a listener
for each language to summarise the passage and flag omissions, name or
number errors and distracting pronunciation. Keep feedback anonymous and
exclude sermon content. Record the provider choice or the remaining blocker
in the backlog once this evidence is available.
