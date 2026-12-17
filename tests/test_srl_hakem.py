import json
import sys

sys.path.insert(0, "scripts")
import srl_hakem as h  # noqa: E402

ROWS = [
    {"no": 1, "cumle": "x", "deepseek": {"yuklem": "a"}, "claude": {"yuklem": "b"}, "fark": ["yuklem"], "a_deepseek": True},
    {"no": 2, "cumle": "y", "deepseek": {"yuklem": "c"}, "claude": {"yuklem": "c"}, "fark": [], "a_deepseek": False, "kontrol": True},
]


def _tur(tmp, n, ck, ak):
    for hk, kk in (("claude", ck), ("antigravity", ak)):
        (tmp / f"tur{n}_{hk}.json").write_text(json.dumps({"kararlar": kk}), encoding="utf-8")
    h.tur(n)


def test_rounds_and_accuracy(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "D", tmp_path)
    h.save(tmp_path / "gorev_tur1.json", h.maddeler(ROWS))
    _tur(tmp_path, 1, [{"id": "K01", "karar": "A"}, {"id": "D01", "karar": "evet"}],
         [{"id": "K01", "karar": "B"}, {"id": "D01", "karar": "evet"}])
    g2 = h.load(tmp_path / "gorev_tur2.json")
    assert [m["id"] for m in g2] == ["K01"] and g2[0]["onceki"]["antigravity"]["karar"] == "B"
    _tur(tmp_path, 2, [{"id": "K01", "karar": "A"}], [{"id": "K01", "karar": "A"}])
    uz = h.load(tmp_path / "uzlasi.json")
    assert uz["K01"]["karar"] == "A" and uz["K01"]["tur"] == 2
    s = h.dogruluk(ROWS, uz)  # A = deepseek doğru; uyuşan 1 çerçeve, kontrol evet -> birlikte yanılma 0
    assert s["deepseek_dogruluk"] == 1.0 and s["claude_dogruluk"] == 0.5
