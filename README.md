# FaithEcho

Live English and French captions and speech for Swedish church services.

**Current status** — Attendees can [scan a QR code](docs/captions.md)
and read English or French captions with optional Swedish text. Tap
**Listen** to hear translated speech through headphones. Run a sample
service offline or connect a local RTMP push to paid recognition and
speech synthesis.

## Get started

Install [uv](https://docs.astral.sh/uv/) and GNU Make. Run these commands
from the repository root. No API credentials or Node.js installation are needed.

```sh
make run
```

Open [the sample service](http://127.0.0.1:8000) on this computer. Switch
languages or turn on **Show Swedish** as the example captions arrive.
Sample playback uses an installed voice in the selected language.
The [live setup](docs/captions.md#use-a-swedish-recording-with-paid-providers)
requires both Soniox and Google keys and incurs costs even with no listeners.
Stop it with Ctrl+C. For another port, use `make run PORT=8080`.
The [QR preview](http://127.0.0.1:8000/join) points to this computer only.
Follow [the phone guide](docs/captions.md) to display a code for the LAN.

## Compare English phrasing

With `make run`, open the [English comparison](http://127.0.0.1:8000/compare)
to step through four offline examples. During a sermon rehearsal, use
the printed `/compare` link to compare current and edited captions from
the same stream. Choose **Hold text** to rate a passage, then **Resume live**.
Use **Download totals** before the session ends to keep anonymous counts.
The [review guide](docs/english-phrasing.md) explains which edits to check.
Attendee captions and speech stay unchanged.

## Rehearse with a Chrome tab

Play a service in desktop Chrome without downloading a copy. Follow the
[tab capture guide](docs/browser-capture.md) for phone setup, region
selection and a free local receiver test. Live translation incurs charges.

Start `make sermon-server` in one terminal and `make browser-capture` in
another. Open the [capture page](http://127.0.0.1:8765/) in Chrome on the
same computer. Click **Start capture**, choose the service tab and enable
**Share tab audio**. Use **Stop capture** when finished.

## Rehearse with the sample sermon

Install [FFmpeg](docs/rtmp.md), put the recording at `local/sample_sermon.wav`
and set the [provider keys](docs/sample-trial.md#run-a-paid-trial) in a private
`.env`. **Streaming sends audio to paid services even if nobody joins.**
Use a recording cleared for the selected region. The default is EU. For a
US project, add `SONIOX_REGION=us` to the server command.

In the first terminal, start the server on this computer.

```sh
make sermon-server
```

For phones on a trusted network, use `make sermon-server HOST=192.168.1.20`
with your computer's LAN address. Open the printed `/join` link, scan the
QR code and choose a language. To hear translated speech, connect headphones
to the phone and tap **Listen** or **Écouter** before starting the stream.
Once the server prints `Waiting for rtmp://`, run this in a second terminal
from the same directory.

```sh
make sermon-stream
```

To hear the original Swedish sermon on the Mac while streaming, use
`make sermon-stream MONITOR=1` in the second terminal instead. FFmpeg sends
the same excerpt to the default Mac audio output and to FaithEcho. This
option requires an FFmpeg build with the `audiotoolbox` output device.

The first 135 seconds play in real time. Use `make sermon-stream DURATION=30`
for a shorter test or `make sermon-stream DURATION=full` for the whole sermon.
When playback ends, the server waits for another stream. Stop it with Ctrl+C.
If port 1935 is busy, pass the same `RTMP_PORT=19355` to both commands.

## Development

Install the matching headless Chromium for browser tests after cloning
or updating Playwright. On Linux, add `--with-deps` if system libraries
are missing.

```sh
uv run --locked playwright install --only-shell chromium
make check
```

| Command | Purpose |
| --- | --- |
| `make sync` | Install Python 3.12 and locked dependencies into the project environment using uv. |
| `make check` | Sync, check formatting, lint, type-check and run the default tests, as in CI. |
| `make format` | Apply Ruff formatting. |
| `make lint` | Check formatting and lint without editing files. |
| `make typecheck` | Run mypy in strict mode. |
| `make test` | Run pytest with external provider tests excluded. |

Use `uv run --locked pytest tests/integration -q` for focused feedback.
Install FFmpeg to include the loopback RTMP test. It skips locally when
`ffmpeg` is missing and runs in CI.
Keep local recordings under the ignored `local/` directory, outside the
served files. Do not commit credentials or service content.

## Contributing

Start each task from an up-to-date `main` on a short-lived branch such as
`feature/fe-01-provider-evaluation`. Make focused commits, run `make check`
and open a [pull request](.github/pull_request_template.md) targeting `main`.

CI runs on pull requests targeting `main` and on pushes to `main`. To squash
merge, bring the branch up to date, resolve review conversations and wait
for the required `check` job to pass. GitHub deletes the merged branch.
Coding agents must obtain explicit user approval before merging.

## Project guide

- [Specification and pilot criteria](SPEC.md)
- [Prioritised backlog](docs/backlog.md)
- [Provider comparison and two-hour cost estimates](docs/provider-evaluation.md)
- [Run and evaluate a short sample](docs/sample-trial.md)
- [Check local RTMP pushes and session recovery](docs/rtmp.md)
- [Follow live captions on phones](docs/captions.md)
- [Interview testers with the listener questionnaire](docs/listener-questionnaire.md)
- [Architecture](docs/architecture.md) and [initial decision](docs/adr/0001-local-service.md)
- [Working agreements for coding agents](AGENTS.md)
