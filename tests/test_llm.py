from types import SimpleNamespace

from tvacc import llm


def _fake(text, calls):
    def create(**kw):
        calls.append(kw)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def _run(monkeypatch, tmp_path, text, calls):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(llm, "_client", lambda p: _fake(text, calls))
    return llm.chat("deepseek", [{"role": "user", "content": "merhaba"}])


def test_empty_reply_not_cached(monkeypatch, tmp_path):
    calls = []
    assert _run(monkeypatch, tmp_path, "  \n", calls) == "  \n"
    assert list(tmp_path.glob("*.json")) == []


def test_reply_cached_and_reused(monkeypatch, tmp_path):
    calls = []
    assert _run(monkeypatch, tmp_path, "selam", calls) == "selam"
    assert len(list(tmp_path.glob("*.json"))) == 1
    assert _run(monkeypatch, tmp_path, "baska", calls) == "selam"
    assert len(calls) == 1
