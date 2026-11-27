import pytest

from tvacc import gaps, mix


def clips(n):
    return [{"id": i, "wav": f"g{i}.wav", "at": i * 2.0, "duration": 1.0, "placed": True} for i in range(n)]


def test_single_rate_limit():
    assert mix.MAX_TTS_RATE == gaps.MAX_TTS_RATE == 1.2
    assert not hasattr(mix, "MAX_RATE")


def test_render_filter_goes_to_file(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, check):
        i = cmd.index("-/filter_complex")
        seen["cmd"] = cmd
        seen["text"] = open(cmd[i + 1], encoding="utf-8").read()
        seen["path"] = cmd[i + 1]

    monkeypatch.setattr(mix.subprocess, "run", fake_run)
    mix.render("v.mp4", clips(20), tmp_path / "o.mp4")
    assert "amix=inputs=21" in seen["text"]
    assert not any("amix" in a for a in seen["cmd"])
    import os
    assert not os.path.exists(seen["path"])  # geçici dosya silinir


def test_render_too_long_command_errors(monkeypatch, tmp_path):
    monkeypatch.setattr(mix.subprocess, "run", lambda *a, **k: pytest.fail("çağrılmamalı"))
    with pytest.raises(ValueError, match="karakter"):
        mix.render("v.mp4", [{**c, "wav": "x" * 200 + ".wav"} for c in clips(200)], tmp_path / "o.mp4")
