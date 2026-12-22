import sys
sys.path.insert(0, "scripts")
from eval_systems import fill_silence, split_means, _items


def test_fill_and_silence():
    assert fill_silence("x", "y") == {"fill": True, "silence": None}
    assert fill_silence("x", "") == {"fill": False, "silence": None}
    assert fill_silence("", "") == {"fill": None, "silence": True}
    assert fill_silence("", "y") == {"fill": None, "silence": False}


def test_split_means():
    rows = [{"subset": "human", "a": 1.0}, {"subset": "silver", "a": 0.0}, {"subset": "silver", "a": None}]
    m = split_means(rows, "a")
    assert m["human"]["mean"] == 1.0 and m["silver"]["n"] == 1 and m["all"]["mean"] == 0.5


def test_items_fields():
    d = {"gaps": [{"id": 1, "betimleme": "a", "betimleme_ham": "b"}]}
    assert _items(d, None) == {1: "a"} and _items(d, "betimleme_ham") == {1: "b"}


def test_load_ablation_and_paired(tmp_path, monkeypatch):
    import json
    import eval_systems as es
    monkeypatch.setattr(es, "INTERIM", tmp_path)
    for k in ("tam", "m2siz"):
        (tmp_path / "ablation" / k).mkdir(parents=True)
        (tmp_path / "ablation" / k / "c.json").write_text(json.dumps(
            {"gaps": [{"id": 0, "betimleme": k, "betimleme_ham": k + "_ham"}]}), encoding="utf-8")
    assert es.load_system("abl:m3suz", "c") == {0: "tam_ham"}
    assert es.load_system("abl:m2siz", "c") == {0: "m2siz"}
    assert es.load_system("abl:genis", "c") is None
    mk = lambda v, f: [{"clip": "c", "gid": i, "subset": "human", "chrf": x, "bertscore": x, "fill": g}
                       for i, (x, g) in enumerate(zip(v, f))]
    r = es.paired(mk([.5, .4, .3, .2, .1, .6], [True] * 6), mk([.4, .3, .2, .1, .0, .5], [True, True, False, False, False, False]))
    assert r["human"]["chrf"]["mean_diff"] < 0 and r["human"]["fill"]["a_only"] == 4
