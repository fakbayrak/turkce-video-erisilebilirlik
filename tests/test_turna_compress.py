import torch

from tvacc.turna_compress import compress_turna, ensure_eos, select_best_candidate


class _FakeTokenizer:
    def __init__(self, decoded_batches: list[list[str]], eos_token_id: int = 1, pad_token_id: int = 0) -> None:
        self.prompts: list[str] = []
        self._batches = list(decoded_batches)
        self.eos_token_id = eos_token_id
        self.pad_token_id = pad_token_id

    def __call__(self, prompt: str, return_tensors: str = "pt", truncation: bool = True, max_length: int = 160):
        self.prompts.append(prompt)
        # T5TokenizerFast gibi sonunda EOS üretmeyen tokenizer davranışını taklit eder.
        return {
            "input_ids": torch.tensor([[10, 20, 4]], dtype=torch.long),
            "attention_mask": torch.tensor([[1, 1, 1]], dtype=torch.long),
        }

    def batch_decode(self, out_ids, skip_special_tokens: bool = True) -> list[str]:
        return self._batches.pop(0)


class _FakeModel:
    def __init__(self) -> None:
        self.calls = 0
        self.last_kwargs: dict = {}

    def generate(self, **kwargs):
        self.calls += 1
        self.last_kwargs = kwargs
        return [[0]] * kwargs["num_return_sequences"]


def test_select_best_candidate_prefers_non_copy_closest_and_kept_verb():
    src = "Mavi ceketli küçük çocuk büyük kapının önünde bekliyor."
    cands = [
        src,                          # kaynakla aynı (hedefe sığsa bile tercih edilmez)
        "Çocuk duruyor.",             # 5 hece
        "Çocuk büyük kapıda.",        # 7 hece, kept_verb=False
        "Küçük çocuk bekliyor.",      # 7 hece, kept_verb=True
        "Mavi çocuk bekliyor.",       # 7 hece, kept_verb=True (daha geç beam)
        "Mavi ceketli çocuk bekliyor.",  # 9 hece (sığmaz)
    ]
    text, syl, fits = select_best_candidate(cands, max_syl=8, src=src)
    assert fits is True
    assert syl == 7
    assert text == "Küçük çocuk bekliyor."

    # Kaynakla aynı olan sığsa bile farklı kısa aday tercih edilir.
    src2 = "Adam sokakta."  # 5 hece
    text2, syl2, fits2 = select_best_candidate([src2, "Adam yürür."], max_syl=5, src=src2)
    assert (text2, syl2, fits2) == ("Adam yürür.", 4, True)


def test_select_best_candidate_fallback_and_empty():
    src = "Küçük çocuk beton duvarın ardından bakıyor."
    text, syl, fits = select_best_candidate(
        ["", "   ", "...", "Çocuk beton duvardan bakıyor.", "Çocuk duvardan bakıyor."],
        max_syl=6,
        src=src,
    )
    assert (text, syl, fits) == ("Çocuk duvardan bakıyor.", 8, False)

    assert select_best_candidate(["", "   ", "..."], max_syl=8, src=src) == ("", 0, False)


def test_compress_turna_skip_and_no_op():
    tok = _FakeTokenizer([])
    mdl = _FakeModel()

    r_empty = compress_turna("", max_syl=8, model=mdl, tokenizer=tok)
    assert r_empty["skipped"] == "betimleme yok"
    assert r_empty["fits"] is True and r_empty["attempts"] == 0 and mdl.calls == 0

    r_cap = compress_turna("Adam koşuyor.", max_syl=3, model=mdl, tokenizer=tok)
    assert r_cap["skipped"] == "kapasite < 4"
    assert r_cap["fits"] is True and r_cap["attempts"] == 0 and mdl.calls == 0

    r_fit = compress_turna("Adam koşuyor.", max_syl=8, model=mdl, tokenizer=tok)
    assert r_fit["text"] == "Adam koşuyor."
    assert r_fit["syl"] == 5 and r_fit["fits"] is True and r_fit["attempts"] == 0 and mdl.calls == 0


def test_compress_turna_retry_and_merge_candidates():
    src = "Küçük çocuk beton duvarın ardından bakıyor."  # 15 hece
    tok = _FakeTokenizer([
        # Tur 1 (hedef 7): hepsi > 7
        ["Çocuk beton duvardan bakıyor.", "Çocuk duvardan bakıyor."],
        # Tur 2 (hedef 5 = 7 - 2): 7 hecelik uygun aday geliyor
        ["Çocuk bakıyor.", "Çocuk duvarda bakar."],
    ])
    mdl = _FakeModel()
    res = compress_turna(src, max_syl=7, model=mdl, tokenizer=tok, num_beams=2, retry_step=2)
    assert mdl.calls == 2
    assert res["attempts"] == 2
    assert res["fits"] is True
    assert res["text"] == "Çocuk duvarda bakar."
    assert res["syl"] == 7
    assert tok.prompts == [
        f"kisalt <hece:7>: {src}",
        f"kisalt <hece:5>: {src}",
    ]
    assert len(res["candidates"]) == 4


def test_compress_turna_no_retry_when_below_min_capacity():
    src = "Küçük çocuk beton duvarın ardından bakıyor."
    tok = _FakeTokenizer([
        ["Çocuk beton duvardan bakıyor.", "Çocuk duvardan bakıyor."],
    ])
    mdl = _FakeModel()
    # max_syl=5 -> retry_step=2 ile 3 < MIN_CAPACITY(4), tekrar denememeli.
    res = compress_turna(src, max_syl=5, model=mdl, tokenizer=tok, num_beams=2, retry_step=2)
    assert mdl.calls == 1
    assert res["attempts"] == 1
    assert res["fits"] is False
    assert res["text"] == "Çocuk duvardan bakıyor."
    assert res["syl"] == 8


def test_ensure_eos_and_generate_passes_eos():
    assert ensure_eos([10, 20, 4], eos_id=1, max_length=10) == [10, 20, 4, 1]
    assert ensure_eos([10, 20, 1], eos_id=1, max_length=10) == [10, 20, 1]
    assert ensure_eos([10, 20, 30, 40], eos_id=1, max_length=3) == [10, 20, 1]
    assert ensure_eos([10, 20, 30, 1], eos_id=1, max_length=3) == [10, 20, 1]
    assert ensure_eos([], eos_id=1, max_length=3) == [1]

    src = "Küçük çocuk beton duvarın ardından bakıyor."
    tok = _FakeTokenizer([["Çocuk bakıyor.", "Çocuk duvardan."]], eos_token_id=1, pad_token_id=0)
    mdl = _FakeModel()
    res = compress_turna(src, max_syl=8, model=mdl, tokenizer=tok, num_beams=2)
    assert res["fits"] is True
    assert mdl.last_kwargs["input_ids"][0].tolist() == [10, 20, 4, 1]
    assert mdl.last_kwargs["attention_mask"][0].tolist() == [1, 1, 1, 1]
    assert mdl.last_kwargs["eos_token_id"] == 1
    assert mdl.last_kwargs["pad_token_id"] == 0
