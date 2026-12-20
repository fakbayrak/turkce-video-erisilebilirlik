"""Aktif konusmaci sezgisi (tek yuz) ve SPEAKER_xx -> ad birlestirme (kadro foto / diyalog)."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

PAD = 0.25  # tur penceresi her iki yandan genisletilir (0,5 sn izgarasi icin)
MIN_SINGLE = 2  # bir turun yuz kanıtı icin en az tek-yuzlu ornek
MIN_SINGLE_RATIO = 0.6  # yuz gorulen orneklerin en az bu kadari tek yuz
MIN_CLUSTER_RATIO = 0.8  # tek-yuzlu orneklerin ayni kumede olma orani
LINK_SHARE = 0.6  # konusmaci->kume oy payi
LINK_MIN_TURNS = 2
UNKNOWN = "Belirsiz"


def turn_cluster(dets: list[dict], t0: float, t1: float) -> int | None:
    """[t0,t1] icinde tek-yuz kuralina gore konusanin kumesi; kural saglanmazsa None."""
    by_t: dict[float, list[dict]] = defaultdict(list)
    for d in dets:
        if t0 - PAD <= d["t"] <= t1 + PAD:
            by_t[d["t"]].append(d)
    singles = [v[0] for v in by_t.values() if len(v) == 1]
    if len(singles) < MIN_SINGLE or len(singles) / len(by_t) < MIN_SINGLE_RATIO:
        return None
    top, n = Counter(d["cluster"] for d in singles).most_common(1)[0]
    return top if top >= 0 and n / len(singles) >= MIN_CLUSTER_RATIO else None


def link_speakers(turns: list[dict]) -> dict[str, dict]:
    """turns: [{speaker, cluster|None}] -> konusmaci -> {cluster, share, n, guven} (oy cokluğu)."""
    votes: dict[str, Counter] = defaultdict(Counter)
    for t in turns:
        if t["speaker"] and t["cluster"] is not None:
            votes[t["speaker"]][t["cluster"]] += 1
    out = {}
    for sp, c in votes.items():
        top, n = c.most_common(1)[0]
        tot = sum(c.values())
        share = n / tot
        if share >= LINK_SHARE and tot >= LINK_MIN_TURNS:
            out[sp] = {"cluster": top, "share": round(share, 3), "n": tot,
                       "guven": round(share * tot / (tot + 1), 3)}
    return out


def merge_names(links: dict[str, dict], cluster_names: dict[int, str | None],
                dialogue: dict[str, str | None], speakers: list[str]):
    """Ad onceligi: foto > diyalog > yok. Doner: (speakers, clusters, conflicts)."""
    spk: dict[str, dict] = {}
    clusters: dict[int, dict] = {c: {"ad": n, "kaynak": "foto"}
                                 for c, n in cluster_names.items() if n and n != UNKNOWN}
    conflicts: list[dict] = []
    for sp in speakers:
        link, dname = links.get(sp), dialogue.get(sp)
        fname = cluster_names.get(link["cluster"]) if link else None
        fname = fname if fname and fname != UNKNOWN else None
        conf = link["guven"] if link else 0.0
        if fname and dname and fname != dname:
            conflicts.append({"speaker": sp, "yuz_adi": fname, "diyalog_adi": dname,
                              "cluster": link["cluster"]})
        if fname:
            spk[sp] = {"ad": fname, "kaynak": "foto", "guven": conf}
        elif dname:
            spk[sp] = {"ad": dname, "kaynak": "diyalog", "guven": conf or 0.5}
            if link:  # kadro fotosu olmayan karakter: ad kumeye de aktarilir
                cur = clusters.get(link["cluster"])
                if cur is None:
                    clusters[link["cluster"]] = {"ad": dname, "kaynak": "diyalog+yuz"}
                    spk[sp]["kaynak"] = "diyalog+yuz"
                elif cur["ad"] == dname and cur["kaynak"] == "diyalog+yuz":
                    spk[sp]["kaynak"] = "diyalog+yuz"
                elif cur["ad"] != dname:
                    conflicts.append({"speaker": sp, "kume_adi": cur["ad"], "diyalog_adi": dname,
                                      "cluster": link["cluster"], "tur": "kume_cakisma"})
        else:
            spk[sp] = {"ad": None, "kaynak": None, "guven": 0.0}
    return spk, clusters, conflicts


def build(clip: str, transcript: dict, faces: dict, dialogue_map: dict) -> dict:
    segs = [s for s in transcript.get("segments", []) if s.get("speaker")]
    dets = faces.get("detections", [])
    turns = [{"start": s["start"], "end": s["end"], "speaker": s["speaker"],
              "cluster": turn_cluster(dets, s["start"], s["end"])} for s in segs]
    links = link_speakers(turns)
    names = {c["cluster"]: c.get("name") for c in faces.get("clusters", [])}
    dialogue = {sp: (i.get("ad") if i.get("durum") == "atandi" else None)
                for sp, i in dialogue_map.items()}
    speakers = sorted({t["speaker"] for t in turns})
    spk, clusters, conflicts = merge_names(links, names, dialogue, speakers)
    for sp in spk:
        spk[sp]["kume"] = links.get(sp, {}).get("cluster")
    return {"klip": clip, "konusmacilar": spk,
            "kumeler": {str(k): v for k, v in clusters.items()},
            "cakismalar": conflicts,
            "turlar": [{"start": t["start"], "end": t["end"], "speaker": t["speaker"],
                        "aktif_kume": t["cluster"]} for t in turns]}


def speaker_names(result: dict) -> dict[str, str]:
    """subtitles.build_cues(speaker_names=...) icin SPEAKER_xx -> ad."""
    return {sp: v["ad"] for sp, v in result["konusmacilar"].items() if v["ad"]}


def load(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
