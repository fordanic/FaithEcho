import io
import wave
from pathlib import Path

import pytest

from faithecho.sample import Caption, Speech
from faithecho.trial import Result, load_clip, word_error_rate


def test_load_clip_keeps_only_matching_reference_sections(tmp_path: Path) -> None:
    source = tmp_path / "input.wav"
    with wave.open(str(source), "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(bytes(32000) + b"ab" * 16000 + bytes(32000))
    text = tmp_path / "input.txt"
    text.write_text("[00:00 – 00:01]\nFörst.\n[00:01 – 00:02]\nHej!\n[00:02 – 00:03]\nSlut.")
    assert load_clip(source, text, 1, 1) == (b"ab" * 16000, "Hej!")
    with pytest.raises(ValueError):
        load_clip(source, text, 1, 5)


def test_word_error_rate_ignores_case_and_punctuation() -> None:
    assert word_error_rate("Hej, alla här!", "HEJ alla där") == pytest.approx(1 / 3)
    assert word_error_rate("Före efter", "Före och efter") == 0.5
    assert word_error_rate("En två tre", "en") == pytest.approx(2 / 3)


def test_report_is_aggregate_only_and_review_uses_valid_audio() -> None:
    result = Result()
    result.add(Caption("Känsligt", "Private.", 10.0), 11.5)
    result.add(Speech(bytes(48000), 10.0), 13.0)
    report = result.summary("Känsligt")
    assert report["caption_p50_s"] == 1.5
    assert report["first_audio_lag_s"] == 3.0
    assert report["audio_s"] == 1.0
    assert report["swedish_wer"] == 0.0
    assert "Känsligt" not in str(report) and "Private" not in str(report)
    with wave.open(io.BytesIO(result.wav()), "rb") as wav:
        assert wav.getnframes() == wav.getframerate() == 24000


def test_playback_estimate_accounts_for_previous_audio() -> None:
    result = Result()
    result.add(Caption("Hej", "Hello", 5), 6)
    result.add(Speech(bytes(48000 * 4), 5), 7)
    result.add(Speech(bytes(48000), 7), 8)
    report = result.summary("Hej")
    assert report["last_audio_lag_s"] == 1
    assert report["last_playback_lag_s"] == 4


def test_reject_partial_reference_section(tmp_path: Path) -> None:
    source = tmp_path / "input.wav"
    with wave.open(str(source), "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(bytes(64000))
    text = tmp_path / "input.txt"
    text.write_text("[00:00 - 00:02]\nHej")
    with pytest.raises(ValueError, match="complete transcript"):
        load_clip(source, text, 0, 1)
