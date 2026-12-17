import sys

sys.path.insert(0, "scripts")
from srl_llm_uyusma import norm, pair  # noqa: E402


def test_pair_matches_and_keeps_unmatched():
    a = [{"yuklem": "vermek", "ozne": "Çocuk"}, {"yuklem": "uzaklaşmak", "ozne": "Çocuk"}]
    b = [{"yuklem": "uzaklaşmak", "ozne": "çocuk "}]
    p = pair(a, b)
    assert (a[1], b[0]) in p and (a[0], None) in p and len(p) == 2
    assert norm(a[1], "ozne") == norm(b[0], "ozne")
    assert norm({"olumsuz": None}, "olumsuz") is False
