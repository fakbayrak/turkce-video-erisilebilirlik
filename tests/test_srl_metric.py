from tvacc.srl import _bos, carry_subjects
from tvacc.srl_metric import lower_tr, match_gap, ngram_f, score


def F(**k):
    return _bos(k)


A = F(yuklem="açmak", ozne="Adam", nesne="kapıyı")


def test_ozdes():
    s = score([([A], [A])])
    assert s["P"] == s["R"] == s["F1"] == 1.0 and s["rol"]["ozne"] == 1.0


def test_olumsuzluk():
    assert score([([F(yuklem="açmak", ozne="Adam", olumsuz=True)], [F(yuklem="açmak", ozne="Adam")])])["F1"] == 0


def test_dusen_ozne_tasinir():
    fr = carry_subjects([[A], [F(yuklem="çıkmak", ozne_dusuk=True)]])
    assert fr[1][0]["ozne"] == "Adam"
    ref = [F(yuklem="çıkmak", ozne="Adam")]
    assert score([(fr[1], ref)])["F1"] == 1.0


def test_yakin_yuklem():
    s = score([([F(yuklem="yardım etmek", ozne="Adam")], [F(yuklem="yardım etmek", ozne="Adam")]),
               ([F(yuklem="koşmak", ozne="Adam")], [F(yuklem="koşmuşmak", ozne="Adam")])])
    assert 0.5 < s["F1"] < 1
    assert score([([F(yuklem="açmak")], [F(yuklem="gitmek")])])["F1"] == 0


def test_bos():
    assert score([([], [])]) is None
    s = score([([], [A])])
    assert s["P"] == s["R"] == s["F1"] == 0 and s["n_ref"] == 1
    assert score([([A], [])])["R"] == 0


def test_fazla_aday_precision():
    s = score([([A, F(yuklem="gitmek", ozne="Kadın")], [A])])
    assert s["P"] == 0.5 and s["R"] == 1.0


def test_turkce_lower():
    assert lower_tr("İI") == "iı"
    assert ngram_f("IŞIK", "ışık") == 1.0
    assert match_gap([A], [A])[0] == 1.0
