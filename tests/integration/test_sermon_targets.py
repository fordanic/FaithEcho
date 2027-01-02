"""Check the rehearsal commands without opening a socket or reading private files."""

import shlex
import subprocess


def dry_run(target: str, *options: str) -> list[str]:
    result = subprocess.run(
        ["make", "--no-print-directory", "-n", target, *options],
        capture_output=True,
        text=True,
        check=True,
    )
    return shlex.split(result.stdout.replace("\\\n", " "))


def test_sermon_server_uses_live_mode_only_for_the_rehearsal() -> None:
    server = dry_run("sermon-server", "HOST=192.0.2.1", "SONIOX_REGION=us", "PORT=8080")
    assert "--live" in server
    assert server[server.index("--env-file") + 1] == ".env"
    assert server[server.index("--host") + 1] == "192.0.2.1"
    assert server[server.index("--port") + 1] == "8080"
    assert server[server.index("--soniox-region") + 1] == "us"
    assert "--live" not in dry_run("run")


def test_sermon_stream_limits_playback_and_matches_the_local_listener() -> None:
    stream = dry_run("sermon-stream")
    assert "-re" in stream
    assert stream[stream.index("-i") + 1] == "local/sample_sermon.wav"
    assert stream[stream.index("-t") + 1] == "135"
    assert stream[-1] == "rtmp://127.0.0.1:1935/live/service"

    server = dry_run("sermon-server", "RTMP_PORT=19355")
    full = dry_run("sermon-stream", "RTMP_PORT=19355", "DURATION=full")
    assert server[server.index("--rtmp-port") + 1] == "19355"
    assert full[-1] == "rtmp://127.0.0.1:19355/live/service"
    assert "-t" not in full


def test_mac_monitor_plays_the_same_excerpt_as_the_rtmp_push() -> None:
    assert "audiotoolbox" not in dry_run("sermon-stream")
    stream = dry_run("sermon-stream", "MONITOR=1", "DURATION=30")
    assert stream.count("-i") == 1
    # An input limit applies to both outputs. An output limit would leave one playing.
    assert stream.index("-t") < stream.index("-i")
    assert stream[stream.index("-t") + 1] == "30"
    assert "rtmp://127.0.0.1:1935/live/service" in stream
    assert stream[-3:] == ["-f", "audiotoolbox", "-"]

    full = dry_run("sermon-stream", "MONITOR=1", "DURATION=full")
    assert "-t" not in full
    assert "audiotoolbox" in full
