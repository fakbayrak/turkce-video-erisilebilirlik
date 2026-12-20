import numpy as np

from tvacc import faces


def _unit(rng, base, noise=0.05):
    v = base + noise * rng.standard_normal(base.shape)
    return v / np.linalg.norm(v)


def _bases():
    rng = np.random.default_rng(0)
    return rng, [np.eye(64)[i] for i in range(3)]


def test_cluster_and_match():
    rng, b = _bases()
    embs = np.stack([_unit(rng, b[i % 2]) for i in range(20)])
    labels = faces.cluster_embeddings(embs)
    assert len(set(labels.tolist())) == 2
    assert len({labels[i] for i in range(0, 20, 2)}) == 1
    cents = {int(c): faces._centroid(embs[labels == c]) for c in set(labels.tolist())}
    sizes = {c: int((labels == c).sum()) for c in cents}
    res = faces.match_clusters(cents, {"A": b[0], "B": b[1], "C": b[2]}, sizes)
    assert res[int(labels[0])][0] == "A" and res[int(labels[1])][0] == "B"


def test_unknown_below_threshold_and_small():
    rng, b = _bases()
    c = {0: b[2]}
    assert faces.match_clusters(c, {"A": b[0]}, {0: 10})[0][0] == faces.UNKNOWN
    assert faces.match_clusters({0: b[0]}, {"A": b[0]}, {0: 1})[0][0] == faces.UNKNOWN


def test_ambiguous_margin():
    _, b = _bases()
    mid = (b[0] + b[1]) / np.linalg.norm(b[0] + b[1])
    assert faces.match_clusters({0: mid}, {"A": b[0], "B": b[1]}, {0: 9})[0][0] == faces.UNKNOWN


def test_assign_all_low_quality_det():
    rng, b = _bases()
    dets = [{"t": i, "bbox": [0, 0, 100, 100], "det_score": 0.9, "emb": _unit(rng, b[0])} for i in range(5)]
    dets.append({"t": 9, "bbox": [0, 0, 20, 20], "det_score": 0.9, "emb": _unit(rng, b[0])})  # küçük yüz
    r = faces.assign_all(dets, {"A": b[0]})
    assert [d["name"] for d in dets] == ["A"] * 6 and r["clusters"][0]["n"] == 6
