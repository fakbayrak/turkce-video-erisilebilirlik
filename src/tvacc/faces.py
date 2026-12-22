"""Yüz tespiti, kümeleme ve kadro fotoğraflarıyla eşleme (InsightFace buffalo_l).

Çıktı şeması (data/interim/<klip>.faces.json) için scripts/cluster_faces.py'ye bakın.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np

SAMPLE_FPS = 2.0          # konuşma turları >=0.5 sn; 2 fps hem yüzü yakalar hem maliyeti düşük tutar
MIN_DET_SCORE = 0.60      # kümelemeye giren tespit için
MIN_FACE_PX = 40          # kümelemeye giren tespit için min kenar
ASSIGN_SIM = 0.40         # tespit -> küme merkezi (lider kümeleme)
MERGE_SIM = 0.50          # küme merkezleri arası birleştirme
MATCH_SIM = 0.40          # küme -> karakter eşleme alt sınırı
MATCH_MARGIN = 0.05       # en iyi ile ikinci karakter arası min fark
MIN_CLUSTER_N = 3         # daha küçük kümeler adlandırılmaz
UNKNOWN = "Belirsiz"
CPU_THREADS = 4


def load_face_analysis(det_size: tuple[int, int]) -> tuple[Any, str]:
    import torch  # noqa: F401  (torch'un CUDA 12 / cuDNN 9 DLL'lerini önceden yükler; ORT 1.23 bunlara bağlı)
    import onnxruntime as ort
    from insightface.app import FaceAnalysis

    if "CUDAExecutionProvider" in ort.get_available_providers():
        try:
            app = FaceAnalysis(name="buffalo_l", providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
            app.prepare(ctx_id=0, det_size=det_size)
            return app, "CUDAExecutionProvider"
        except Exception as exc:
            print(f"CUDAExecutionProvider başlatılamadı ({exc}); CPU'ya düşülüyor.", file=sys.stderr)
    # CUDA yüklenemezse (ör. cublasLt64_13.dll yok) CPU; makineyi kilitlememek için iş parçacığı sınırı
    _orig = ort.InferenceSession.__init__

    def _limited(self, path, sess_options=None, *a, **kw):
        sess_options = sess_options or ort.SessionOptions()
        sess_options.intra_op_num_threads = CPU_THREADS
        _orig(self, path, sess_options, *a, **kw)

    ort.InferenceSession.__init__ = _limited
    app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=det_size)
    return app, "CPUExecutionProvider"


def l2_normalize(vec: Any) -> Any | None:
    if vec is None:
        return None
    arr = np.asarray(vec, dtype=np.float32).reshape(-1)
    if arr.size == 0 or not np.all(np.isfinite(arr)):
        return None
    norm = float(np.linalg.norm(arr))
    return None if norm <= 0.0 else arr / norm


def read_image_unicode(img_path: Path) -> Any | None:
    import cv2

    try:
        buf = np.fromfile(str(img_path), dtype=np.uint8)
        return cv2.imdecode(buf, cv2.IMREAD_COLOR) if buf.size else None
    except (OSError, ValueError, cv2.error):
        return None


def detect_video(app: Any, video: str | Path, fps: float = SAMPLE_FPS) -> list[dict[str, Any]]:
    """Videoyu `fps` ile örnekler; her yüz için {t, bbox, det_score, emb} döndürür (video göreli yolla verilmeli)."""
    import cv2

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise OSError(f"video açılamadı: {video}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, round(src_fps / fps))
    out: list[dict[str, Any]] = []
    i = 0
    while cap.grab():
        if i % step == 0:
            ok, frame = cap.retrieve()
            if ok:
                t = i / src_fps
                for f in app.get(frame):
                    emb = l2_normalize(getattr(f, "normed_embedding", None))
                    if emb is None:
                        continue
                    out.append({
                        "t": round(t, 3),
                        "bbox": [round(float(v), 1) for v in f.bbox],
                        "det_score": round(float(f.det_score), 4),
                        "emb": emb,
                    })
        i += 1
    cap.release()
    return out


def is_good(det: dict[str, Any]) -> bool:
    x0, y0, x1, y1 = det["bbox"]
    return det["det_score"] >= MIN_DET_SCORE and min(x1 - x0, y1 - y0) >= MIN_FACE_PX


def _centroid(embs: np.ndarray) -> np.ndarray:
    c = embs.mean(axis=0)
    return c / (np.linalg.norm(c) or 1.0)


def cluster_embeddings(embs: np.ndarray, assign_sim: float = ASSIGN_SIM, merge_sim: float = MERGE_SIM) -> np.ndarray:
    """Lider kümeleme (en yakın merkez >= assign_sim) + merkez birleştirme. Etiket dizisi döner."""
    n = len(embs)
    labels = np.full(n, -1, dtype=int)
    sums: list[np.ndarray] = []
    for i in range(n):
        if sums:
            cents = np.stack([s / np.linalg.norm(s) for s in sums])
            sims = cents @ embs[i]
            j = int(np.argmax(sims))
            if sims[j] >= assign_sim:
                labels[i] = j
                sums[j] = sums[j] + embs[i]
                continue
        sums.append(embs[i].copy())
        labels[i] = len(sums) - 1
    # shortcut: merkezler sabit sırayla birleşir (tek geçiş tekrarlı); küme sayısı küçük olduğundan yeterli
    while True:
        cents = np.stack([s / np.linalg.norm(s) for s in sums])
        sim = cents @ cents.T
        np.fill_diagonal(sim, -1)
        a, b = np.unravel_index(int(np.argmax(sim)), sim.shape)
        if sim[a, b] < merge_sim:
            break
        a, b = min(a, b), max(a, b)
        sums[a] = sums[a] + sums[b]
        del sums[b]
        labels[labels == b] = a
        labels[labels > b] -= 1
    return labels


def match_clusters(
    centroids: dict[int, np.ndarray],
    cast_embs: dict[str, np.ndarray],
    sizes: dict[int, int],
    match_sim: float | None = None,
    match_margin: float | None = None,
) -> dict[int, tuple[str, float]]:
    """Küme -> (ad, benzerlik). Eşik/marj/boyut sağlanmazsa ad=Belirsiz (en iyi benzerlik yine döner)."""
    names = list(cast_embs)
    sim_min = MATCH_SIM if match_sim is None else match_sim
    margin_min = MATCH_MARGIN if match_margin is None else match_margin
    res: dict[int, tuple[str, float]] = {}
    for cid, c in centroids.items():
        if not names:
            res[cid] = (UNKNOWN, 0.0)
            continue
        sims = np.array([float(c @ cast_embs[n]) for n in names])
        order = np.argsort(-sims)
        best = float(sims[order[0]])
        second = float(sims[order[1]]) if len(names) > 1 else -1.0
        ok = best >= sim_min and best - second >= margin_min and sizes[cid] >= MIN_CLUSTER_N
        res[cid] = (names[order[0]] if ok else UNKNOWN, round(best, 4))
    return res


def assign_all(dets: list[dict[str, Any]], cast_embs: dict[str, np.ndarray],
               match_sim: float | None = None, match_margin: float | None = None) -> dict[str, Any]:
    """Tespitleri kümele, adlandır. dets yerinde `cluster`,`name`,`sim` alanlarıyla zenginleşir.

    Düşük kaliteli tespitler kümelemeye girmez; en yakın merkeze ASSIGN_SIM üstündeyse o kümeye, değilse -1/Belirsiz.
    """
    good = [d for d in dets if is_good(d)]
    clusters: list[dict[str, Any]] = []
    if good:
        labels = cluster_embeddings(np.stack([d["emb"] for d in good]))
        for d, l in zip(good, labels):
            d["cluster"] = int(l)
        cents = {int(c): _centroid(np.stack([d["emb"] for d, l in zip(good, labels) if l == c])) for c in set(labels.tolist())}
        sizes = {c: int((labels == c).sum()) for c in cents}
        named = match_clusters(cents, cast_embs, sizes, match_sim, match_margin)
        for d in dets:
            if "cluster" not in d:
                sims = {c: float(v @ d["emb"]) for c, v in cents.items()}
                c = max(sims, key=sims.get)
                d["cluster"] = c if sims[c] >= ASSIGN_SIM else -1
        for c in sorted(cents):
            mem = [d for d in dets if d["cluster"] == c]
            rep = max((d for d in mem if is_good(d)), key=lambda d: d["det_score"])
            clusters.append({"cluster": c, "name": named[c][0], "sim": named[c][1], "n": len(mem), "rep_t": rep["t"], "rep_bbox": rep["bbox"]})
    else:
        named = {}
        for d in dets:
            d["cluster"] = -1
    byc = {c["cluster"]: c for c in clusters}
    for d in dets:
        c = byc.get(d["cluster"])
        d["name"] = c["name"] if c else UNKNOWN
        d["sim"] = c["sim"] if c else 0.0
    return {"clusters": clusters}


def build_cast_embeddings(app: Any, cast_dir: Path, cast: dict[str, Any]) -> dict[str, np.ndarray]:
    """Karakter -> ortalama embedding (yalnız tek yüzlü, tespit edilebilen fotoğraflar)."""
    out: dict[str, np.ndarray] = {}
    for ch in cast.get("karakterler", []):
        if ch.get("foto_yok"):
            continue
        embs = []
        for f in ch.get("fotolar", []):
            img = read_image_unicode(cast_dir / f)
            faces = app.get(img) if img is not None else []
            if len(faces) == 1:
                e = l2_normalize(faces[0].normed_embedding)
                if e is not None:
                    embs.append(e)
        if embs:
            out[ch["ad"]] = _centroid(np.stack(embs))
    return out
