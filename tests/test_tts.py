from types import SimpleNamespace

from tvacc import tts


def test_eleven_retries_without_language_code(monkeypatch, tmp_path):
    bodies = []

    def post(url, **kw):
        bodies.append(kw["json"])
        if len(bodies) == 1:
            return SimpleNamespace(status_code=400, text="bad language_code", raise_for_status=lambda: None)
        return SimpleNamespace(status_code=200, text="", content=b"\0\0" * 100, raise_for_status=lambda: None)

    monkeypatch.setattr("requests.post", post)
    monkeypatch.setattr(tts, "_trim_to_wav", lambda *a, **k: None)
    monkeypatch.setenv("ELEVENLAB_API_KEY", "sahte")
    tts._eleven("merhaba", tmp_path / "o.wav", "kadin", 1.0)
    assert len(bodies) == 2
    assert "language_code" in bodies[0]
    assert "language_code" not in bodies[1]
