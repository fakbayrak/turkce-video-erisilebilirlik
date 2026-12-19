"""ref_metrics modülü için birim testleri (.xlsx okuyucu, BLEU/chrF, BERTScore mock, Spearman)."""
import types
import zipfile
from pathlib import Path

import torch

from tvacc import ref_metrics
from tvacc.ref_metrics import (
    bertscore_pairs,
    bleu_chrf_corpus,
    bleu_chrf_pair,
    load_human_references,
    read_xlsx_sheets,
    spearman,
)


def _write_minimal_xlsx(path: Path, empty_referans: bool = False) -> None:
    """Aradaki boş hücreyi atlayan ('r' koordinatlı), inlineStr ve ondalıklı boşluk ID'li minimal .xlsx üretir."""
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>'
            "</Relationships>",
        )
        z.writestr(
            "xl/workbook.xml",
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Yönerge" sheetId="1" r:id="rId1"/>'
            '<sheet name="Referans" sheetId="2" r:id="rId2"/></sheets></workbook>',
        )
        z.writestr(
            "xl/sharedStrings.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            "<si><t>Klip</t></si><si><t>Boşluk</t></si><si><t>Not</t></si>"
            "<si><t>Referans betimleme</t></si><si><t>bavul</t></si>"
            "</sst>",
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
            '<row r="1"><c r="A1" t="inlineStr"><is><t>Yönerge metni</t></is></c></row>'
            "</sheetData></worksheet>",
        )
        sheet2_body = (
            ""
            if empty_referans
            else (
                '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c>'
                '<c r="C1" t="s"><v>2</v></c><c r="D1" t="s"><v>3</v></c></row>'
                '<row r="2"><c r="A2" t="s"><v>4</v></c><c r="B2"><v>10.0</v></c>'
                '<c r="D2" t="inlineStr"><is><t>Kadın yürüyor.</t></is></c></row>'
            )
        )
        z.writestr(
            "xl/worksheets/sheet2.xml",
            f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{sheet2_body}</sheetData></worksheet>',
        )


def test_read_xlsx_sparse_inline_and_float_gap(tmp_path: Path):
    xlsx = tmp_path / "ref.xlsx"
    _write_minimal_xlsx(xlsx)
    sheets = read_xlsx_sheets(xlsx)
    assert sheets["Yönerge"][0] == ["Yönerge metni"]
    assert sheets["Referans"][1] == ["bavul", "10.0", "", "Kadın yürüyor."]
    assert load_human_references(xlsx) == {"bavul": {10: "Kadın yürüyor."}}

    empty_xlsx = tmp_path / "empty_ref.xlsx"
    _write_minimal_xlsx(empty_xlsx, empty_referans=True)
    assert load_human_references(empty_xlsx) == {}


def test_bleu_chrf_exact_empty_and_none():
    exact = bleu_chrf_pair("Kadın kapıyı açıyor.", "Kadın kapıyı açıyor.")
    assert exact["bleu"] > 0.99
    assert exact["chrf"] > 0.99
    assert bleu_chrf_pair("", "Kadın kapıyı açıyor.") == {"bleu": 0.0, "chrf": 0.0}
    corp = bleu_chrf_corpus([("Kadın kapıyı açıyor.", "Kadın kapıyı açıyor."), (None, "Adam bakıyor.")])
    assert 0.0 < corp["corpus_chrf"] < 1.0


def test_spearman_handles_none_nan_and_constant():
    res = spearman([1.0, 2.0, None, float("nan"), 4.0, 5.0], [10.0, 20.0, 99.0, 88.0, 40.0, 50.0])
    assert res["n"] == 4
    assert res["rho"] is not None and abs(res["rho"] - 1.0) < 1e-6
    const = spearman([1.0, 1.0, 1.0], [1.0, 2.0, 3.0])
    assert const["rho"] is None and const["n"] == 3


def test_bertscore_pairs_mock_special_tokens_and_empty(monkeypatch):
    vocab = {"[CLS]": 101, "[SEP]": 102, "kadın": 1, "yürüyor": 2, "koşuyor": 3}

    class _Batch(dict):
        def to(self, _device):
            return self

    class DummyTokenizer:
        all_special_ids = [101, 102]

        def __call__(self, text, return_tensors="pt", truncation=True, max_length=512):
            toks = [101] + [vocab.get(w, 4) for w in text.lower().replace(".", "").split()] + [102]
            return _Batch(input_ids=torch.tensor([toks], dtype=torch.long))

    class DummyModel:
        def to(self, _device):
            return self

        def eval(self):
            return self

        def __call__(self, input_ids, output_hidden_states=True):
            # Her token ID için deterministik ortogonal birim vektör üret (boyut 8)
            seq = input_ids[0]
            vecs = torch.zeros((1, len(seq), 8), dtype=torch.float32)
            for idx, tid in enumerate(seq.tolist()):
                vecs[0, idx, tid % 8] = 1.0
            hidden = tuple(vecs for _ in range(13))
            return types.SimpleNamespace(hidden_states=hidden)

    import transformers

    monkeypatch.setattr(transformers.AutoTokenizer, "from_pretrained", lambda _m: DummyTokenizer())
    monkeypatch.setattr(transformers.AutoModel, "from_pretrained", lambda _m: DummyModel())

    out = bertscore_pairs(
        [
            ("kadın yürüyor", "kadın yürüyor"),
            ("kadın yürüyor", "kadın koşuyor"),
            ("", "kadın yürüyor"),
        ],
        model_name="dummy",
        layer=ref_metrics.BERTURK_LAYER,
    )
    assert abs(out[0]["F1"] - 1.0) < 1e-6
    assert abs(out[1]["F1"] - 0.5) < 1e-6  # 2 simgeden 1'i eşleşiyor (ortogonal gömmeler)
    assert out[2] == {"P": 0.0, "R": 0.0, "F1": 0.0}
