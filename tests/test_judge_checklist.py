import sys
sys.path.insert(0, "scripts")
from judge_checklist import parse_verdicts, summarize


def test_parse_and_summarize():
    raw = '{"maddeler":[{"id":1,"karar":"cozuldu"},{"id":2,"karar":"kismen"},{"id":3,"karar":"x"},{"id":9,"karar":"cozuldu"}]}'
    v = parse_verdicts(raw)
    assert set(v) == {1, 2, 9}
    assert summarize(v) == {"cozuldu": 1, "kismen": 1, "puan": 1.5}
