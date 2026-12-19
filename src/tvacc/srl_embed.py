"""SRL Metriği V2 için gömme benzerliği, dev tabanı hesabı ve yeniden ölçekleme yardımcıları.

Model: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 (kurulu transformers + torch).
torch/transformers yalnız Embedder ilk kez kullanıldığında içe aktarılır; böylece saf Python testleri hızlı çalışır.
"""
from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from pathlib import Path

from tvacc.srl_metric import SimFn, lower_tr

DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEV_SRL_JSON = Path("data/interim/srl_deneme.srl.json")


class Embedder:
    """Metinleri bellek içi önbellekte mean-pooling + L2 normalize vektörlere gömer."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        device: str | None = None,
        local_files_only: bool = True,
        batch_size: int = 64,
    ) -> None:
        self.model_name = model_name
        self._device_arg = device
        self._local_files_only = local_files_only
        self._batch_size = batch_size
        self._torch = None
        self._tok = None
        self._mdl = None
        self._device: str | None = None
        self._cache: dict[str, object] = {}

    def _ensure_loaded(self) -> None:
        if self._mdl is not None:
            return
        import torch
        from transformers import AutoModel, AutoTokenizer

        self._torch = torch
        self._device = self._device_arg or ("cuda" if torch.cuda.is_available() else "cpu")
        self._tok = AutoTokenizer.from_pretrained(self.model_name, local_files_only=self._local_files_only)
        self._mdl = AutoModel.from_pretrained(self.model_name, local_files_only=self._local_files_only)
        self._mdl = self._mdl.to(self._device).eval()

    def embed(self, texts: Iterable[str | None]) -> None:
        """Önbellekte olmayan boş olmayan metinleri toplu olarak gömer."""
        missing = sorted({t for raw in texts if (t := (raw or "").strip()) and t not in self._cache})
        if not missing:
            return
        self._ensure_loaded()
        torch = self._torch
        with torch.no_grad():
            for start in range(0, len(missing), self._batch_size):
                batch = missing[start : start + self._batch_size]
                enc = self._tok(batch, return_tensors="pt", padding=True, truncation=True, max_length=256).to(self._device)
                out = self._mdl(**enc)
                mask = enc["attention_mask"].unsqueeze(-1).expand(out.last_hidden_state.size()).float()
                pooled = (out.last_hidden_state * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
                vecs = torch.nn.functional.normalize(pooled, p=2, dim=-1).cpu()
                for txt, vec in zip(batch, vecs):
                    self._cache[txt] = vec

    def cosine(self, a: str | None, b: str | None) -> float:
        """İki metnin L2-normalize mean-pooled kozinüs benzerliği."""
        sa, sb = (a or "").strip(), (b or "").strip()
        if not sa or not sb:
            return 0.0
        if sa == sb:
            return 1.0
        self.embed((sa, sb))
        va, vb = self._cache[sa], self._cache[sb]
        return float((va * vb).sum().item())


def compute_dev_baseline(
    srl_json_path: str | Path = DEV_SRL_JSON,
    embedder: Embedder | None = None,
) -> dict:
    """Yalnız dev kliplerindeki (`not item.get("el_yazimi")`) benzersiz yüklem çiftlerinin ortalama kozinüs benzerliği."""
    path = Path(srl_json_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    dev_items = [item for item in data if not item.get("el_yazimi")]
    verbs = sorted(
        {
            norm
            for item in dev_items
            for frame in item.get("cerceveler", [])
            if (norm := lower_tr(frame.get("yuklem") or "").strip())
        }
    )
    if len(verbs) < 2:
        raise ValueError(f"Dev tabanı için en az 2 benzersiz yüklem gerekli; bulunan: {len(verbs)}")

    emb = embedder if embedder is not None else Embedder()
    if hasattr(emb, "embed"):
        emb.embed(verbs)

    sims = [emb.cosine(u, v) for i, u in enumerate(verbs) for v in verbs[i + 1 :]]
    return {
        "model": getattr(emb, "model_name", DEFAULT_MODEL),
        "source": str(path).replace("\\", "/"),
        "n_sentences": len(dev_items),
        "n_unique_verbs": len(verbs),
        "n_pairs": len(sims),
        "b_base": sum(sims) / len(sims),
        "verbs": verbs,
    }


def make_rescaled_sim(sim_fn: SimFn, b_base: float) -> Callable[[str | None, str | None], float]:
    """Kozinüs benzerliğini [b_base, 1.0] aralığından [0.0, 1.0] aralığına doğrusal ölçekler."""
    if b_base >= 1.0:
        raise ValueError(f"b_base 1.0'dan küçük olmalı, alınan: {b_base}")
    denom = 1.0 - b_base

    def rescaled(a: str | None, b: str | None) -> float:
        sa, sb = lower_tr(a or "").strip(), lower_tr(b or "").strip()
        if not sa or not sb:
            return 0.0
        if sa == sb:
            return 1.0
        raw = float(sim_fn(sa, sb))
        return max(0.0, min(1.0, (raw - b_base) / denom))

    return rescaled
