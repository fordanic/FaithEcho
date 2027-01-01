"""Check local RTMP pushes without storing audio or contacting providers."""

import argparse
import subprocess

from .providers import INPUT_RATE


def receive(url: str) -> int:
    """Count decoded mono samples from one FFmpeg listener."""
    # The publisher uses audio-only FLV. Limit probing to avoid buffering
    # several seconds before the first samples reach the pipe.
    source = ["-listen", "1", "-f", "flv", "-probesize", "32", "-analyzeduration", "1", "-i", url]
    output = ["-map", "0:a:0", "-ac", "1", "-ar", str(INPUT_RATE), "-f", "s16le", "pipe:1"]
    with subprocess.Popen(
        ["ffmpeg", "-nostdin", *source, *output],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=0,
    ) as listener:
        assert listener.stdout is not None
        total = 0
        try:
            print(f"Waiting for {url}", flush=True)
            while chunk := listener.stdout.read(8192):
                if total == 0:
                    print("Audio started", flush=True)
                total += len(chunk)
        finally:
            if listener.poll() is None:
                listener.kill()
    return total // 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=1935)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port between 1 and 65535")
    url = f"rtmp://127.0.0.1:{args.port}/live/service"
    while True:
        samples = receive(url)
        if not samples:
            raise SystemExit("No audio received. Check the port and FFmpeg input format.")
        print(f"Audio lost. PCM samples: {samples}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except FileNotFoundError:
        raise SystemExit("Install FFmpeg and put ffmpeg on PATH.") from None
