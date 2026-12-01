from tvacc.llm import parse_json


def test_parse_json_tolerates_surrounding_text():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('{"metin": "x"}\n\nHece: 5 {not json}') == {"metin": "x"}
    assert parse_json("yanıt yok") is None
