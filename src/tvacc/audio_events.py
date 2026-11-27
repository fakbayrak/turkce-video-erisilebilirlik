"""AudioSet (AST) ile ses olayı ve duygusal ses etiketleme (gülme, ağlama, fısıltı, bağırma...)."""
from __future__ import annotations

import wave
from collections import defaultdict

import numpy as np

MODEL_ID = "MIT/ast-finetuned-audioset-10-10-0.4593"
SR = 16000
WIN_S = 1.0
HOP_S = 0.5
MIN_EVENT_S = 0.5
MAX_GAP_S = 0.5

# Türkçe etiket -> (AudioSet sınıf adları, eşik)
WHITELIST: dict[str, tuple[list[str], float]] = {
    "gülme": (["Laughter", "Giggle", "Chuckle, chortle"], 0.30),
    "ağlama": (["Crying, sobbing", "Baby cry, infant cry"], 0.30),
    "fısıltı": (["Whispering"], 0.30),
    "bağırma": (["Shout", "Yell", "Screaming"], 0.40),
    "müzik": (["Music"], 0.40),
    "kapı": (["Door", "Knock", "Slam"], 0.35),
    "ayak sesleri": (["Walk, footsteps"], 0.30),
    "telefon çalıyor": (["Telephone", "Ringtone", "Telephone bell ringing"], 0.35),
    "köpek havlıyor": (["Dog", "Bark"], 0.35),
    "alkış": (["Applause"], 0.35),
    "silah sesi": (["Gunshot, gunfire"], 0.35),
    "araba sesi": (["Vehicle", "Car", "Engine"], 0.45),
    "rüzgâr": (["Wind"], 0.40),
    "yağmur": (["Rain"], 0.40),
    "zil": (["Bell"], 0.35),
    "cam kırılıyor": (["Shatter", "Glass"], 0.35),
}


def read_wav(path: str) -> np.ndarray:
    """16 kHz mono 16-bit wav -> float32. Farklıysa hata verir (ffmpeg ile yeniden örnekle)."""
    with wave.open(path) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (SR, 1, 2):
            raise ValueError(f"{path}: 16 kHz mono 16-bit wav bekleniyor")
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0


def class_indices(id2label: dict) -> dict[str, list[int]]:
    """Beyaz listedeki AudioSet adlarını model indekslerine çevirir; eşleşmeyen ad hata verir."""
    name2id = {v: int(k) for k, v in id2label.items()}
    out = {}
    for tr, (names, _) in WHITELIST.items():
        missing = [n for n in names if n not in name2id]
        if missing:
            raise KeyError(f"AudioSet sınıfı bulunamadı: {missing}")
        out[tr] = [name2id[n] for n in names]
    return out


def merge_events(scores: dict[str, np.ndarray], thresholds: dict[str, float],
                 hop: float = HOP_S, win: float = WIN_S,
                 min_event: float = MIN_EVENT_S, max_gap: float = MAX_GAP_S) -> list[dict]:
    """Etiket başına pencere skorları (n_pencere,) -> birleşik olay listesi (zaman sıralı)."""
    events = []
    for label, sc in scores.items():
        on = np.asarray(sc) >= thresholds[label]
        runs, i = [], 0
        while i < len(on):
            if on[i]:
                j = i
                while j + 1 < len(on) and on[j + 1]:
                    j += 1
                runs.append([i, j])
                i = j + 1
            else:
                i += 1
        merged = []
        for r in runs:  # aralık (j..i pencereleri arası boşluk sn) <= max_gap ise kapat
            if merged and (r[0] * hop) - (merged[-1][1] * hop + win) <= max_gap:
                merged[-1][1] = r[1]
            else:
                merged.append(r)
        for a, b in merged:
            start, end = a * hop, b * hop + win
            if end - start < min_event:
                continue
            events.append({"start": round(start, 3), "end": round(end, 3), "label": label,
                           "score": round(float(np.max(sc[a:b + 1])), 3)})
    return sorted(events, key=lambda e: (e["start"], e["end"], e["label"]))


def window_scores(audio: np.ndarray, batch: int = 16, device: str | None = None):
    """Sigmoid olasılıklar (n_pencere, 527) ve id2label. Modeli ilk çağrıda yükler."""
    import truststore
    truststore.inject_into_ssl()
    import huggingface_hub.file_download as _fd
    _fd.are_symlinks_supported = lambda *a, **k: False  # Windows WinError 1314 yaması
    import torch
    from transformers import ASTFeatureExtractor, ASTForAudioClassification

    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    fe = ASTFeatureExtractor.from_pretrained(MODEL_ID)
    model = ASTForAudioClassification.from_pretrained(MODEL_ID).to(device).eval()
    w, h = int(WIN_S * SR), int(HOP_S * SR)
    if len(audio) < w:
        audio = np.pad(audio, (0, w - len(audio)))
    chunks = [audio[s:s + w] for s in range(0, len(audio) - w + 1, h)]
    out = []
    with torch.no_grad():
        for i in range(0, len(chunks), batch):
            feats = fe(chunks[i:i + batch], sampling_rate=SR, return_tensors="pt").to(device)
            out.append(torch.sigmoid(model(**feats).logits).cpu().numpy())
    return np.concatenate(out), model.config.id2label, device


def detect(audio: np.ndarray, threshold_scale: float = 1.0, device: str | None = None):
    probs, id2label, device = window_scores(audio, device=device)
    idx = class_indices(id2label)
    scores = {tr: probs[:, ids].max(axis=1) for tr, ids in idx.items()}
    th = {tr: min(1.0, WHITELIST[tr][1] * threshold_scale) for tr in WHITELIST}
    return merge_events(scores, th), device
