from PIL import Image

from tvacc.describe import describe_gap, faces_near, mark_frame


def _d(t, name, x0=0, cluster=0):
    return {"t": t, "bbox": [x0, 10, x0 + 40, 60], "name": name, "cluster": cluster}


def test_faces_near_filters_and_dedupes():
    dets = [_d(1.0, "Ali", 50), _d(1.4, "Ali", 60), _d(1.1, "Belirsiz"), _d(1.0, "Veli", 10), _d(1.0, "X", cluster=-1), _d(3.0, "Zeynep")]
    r = faces_near(dets, 1.45)
    assert [d["name"] for d in r] == ["Veli", "Ali"] and r[1]["t"] == 1.4


def test_mark_frame_draws_and_legend(tmp_path):
    Image.new("RGB", (200, 150), (255, 255, 255)).save(tmp_path / "a.jpg")
    leg = mark_frame(tmp_path / "a.jpg", tmp_path / "o" / "a.jpg", [_d(0, "Gül", 20)], 0.5)
    assert leg == [("Gül", "kırmızı")]
    assert Image.open(tmp_path / "o" / "a.jpg").getpixel((10, 20)) != (255, 255, 255)  # kutu çizgisi


def test_flag_off_prompt_unchanged(monkeypatch):
    seen = []
    monkeypatch.setattr("tvacc.describe.chat", lambda p, m, **k: seen.append(m) or '{"betimleme":"x"}')
    gap = {"duration": 2.0, "capacity_syl_fast": 9}
    describe_gap([("boşluk", "a.jpg")], gap, "qwen")
    describe_gap([("boşluk", "a.jpg")], gap, "qwen", legend=[("Gül", "mavi")])
    assert "Gül" not in seen[0][1]["content"] and "Karakter adı kullanma" in seen[0][0]["content"]
    assert "Gül (mavi)" in seen[1][1]["content"] and "KENDİ ADIYLA" in seen[1][0]["content"]
