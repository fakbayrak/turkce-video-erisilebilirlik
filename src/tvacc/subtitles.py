"""Whisper kelime zamanlarindan SRT altyazi kartlari uretir (birebir metin)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

MAX_LINE = 42
MAX_LINES = 2
MIN_DUR = 1.0
MAX_DUR = 7.0
MAX_CPS = 17.0
MIN_GAP = 0.08
SPLIT_GAP = 1.5  # kelimeler arasi bu kadar sessizlik varsa yeni kart
MIN_WORD_CAP = 0.6  # tek kelimenin en uzun süresi: max(MIN_WORD_CAP, WORD_CAP_PER_CHAR * harf)
WORD_CAP_PER_CHAR = 0.15

_SENT = (".", "?", "!", "…")
_COMMA = (",", ":", ";")
# shortcut: kucuk sabit liste, genel sozcuk turu analizi yok; kalite sorunu cikarsa iyilestir
_BREAK_BEFORE = {"ve", "ama", "fakat", "ki", "ya", "veya", "de", "da", "ile", "çünkü",
                 "ancak", "yani", "için", "gibi", "diye", "sonra", "eğer", "hem"}


@dataclass
class Cue:
    start: float
    end: float
    lines: list[str]

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@dataclass
class _Tok:
    text: str
    start: float
    end: float
    spk: str | None


def _tokens(segments: list[dict]) -> list[_Tok]:
    toks: list[_Tok] = []
    for seg in segments:
        s0, s1 = float(seg.get("start", 0)), float(seg.get("end", 0))
        sspk = seg.get("speaker")
        words = seg.get("words") or [{"word": w} for w in (seg.get("text") or "").split()]
        words = [w for w in words if str(w.get("word", "")).strip()]
        n = len(words)
        if not n:
            continue
        times = [(w.get("start"), w.get("end")) for w in words]
        i = 0
        while i < n:  # eksik zamanlar: bilinen komsular arasinda dogrusal enterpolasyon
            if times[i][0] is not None and times[i][1] is not None:
                i += 1
                continue
            j = i
            while j < n and (times[j][0] is None or times[j][1] is None):
                j += 1
            lo = times[i - 1][1] if i > 0 else s0
            hi = times[j][0] if j < n else s1
            hi = max(hi, lo)
            step = (hi - lo) / (j - i)
            for k in range(i, j):
                times[k] = (lo + step * (k - i), lo + step * (k - i + 1))
            i = j
        for w, (a, b) in zip(words, times):
            text = str(w["word"]).strip()
            # WhisperX hizalaması son kelimeyi bazen sonraki sessizliğe uzatır ("lan!" 3,6 sn): süreyi sınırla
            end = min(float(max(a, b)), float(a) + max(MIN_WORD_CAP, WORD_CAP_PER_CHAR * len(text)))
            toks.append(_Tok(text, float(a), end, w.get("speaker") or sspk))
    return toks


def _runs(toks: list[_Tok]) -> list[str]:
    """Konusmaci kosulari; speaker None olan onceki kosuya katilir."""
    runs: list[list[str]] = []
    last = None
    for t in toks:
        # cümle ortasındaki değişim diyarizasyon gürültüsü sayılır (yeni satır açmaz)
        if not runs or (t.spk is not None and last is not None and t.spk != last
                        and runs[-1][-1].endswith(_SENT)):
            runs.append([])
        if t.spk is not None:
            last = t.spk
        runs[-1].append(t.text)
    return [" ".join(r) for r in runs]


def split_lines(text: str) -> list[str] | None:
    """Metni <=2 satira dengeli boler; sigmazsa None."""
    if len(text) <= MAX_LINE:
        return [text]
    words = text.split()
    best, best_cost = None, 1e9
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        if len(a) > MAX_LINE or len(b) > MAX_LINE:
            continue
        cost = abs(len(a) - len(b)) * 0.5
        if a.endswith(_SENT):
            cost -= 12
        elif a.endswith(_COMMA):
            cost -= 8
        if words[i].lower() in _BREAK_BEFORE:
            cost -= 4
        if cost < best_cost:
            best, best_cost = [a, b], cost
    return best


def _layout(toks: list[_Tok]) -> list[str] | None:
    runs = _runs(toks)
    if len(runs) == 1:
        return split_lines(runs[0])
    if len(runs) == 2 and all(len(r) + 2 <= MAX_LINE for r in runs):
        return [f"- {r}" for r in runs]
    return None


def _fits(toks: list[_Tok]) -> bool:
    return toks[-1].end - toks[0].start <= MAX_DUR and _layout(toks) is not None


def _break_score(cur: list[_Tok], i: int) -> int:
    """cur[i] sonrasindan bolmenin onceligi."""
    a = cur[i]
    b = cur[i + 1] if i + 1 < len(cur) else None
    if b is not None and a.spk and b.spk and a.spk != b.spk and a.text.endswith(_SENT):
        return 4
    if a.text.endswith(_SENT):
        return 3
    if a.text.endswith(_COMMA):
        return 2
    return 1 if b is not None and b.text.lower() in _BREAK_BEFORE else 0


def _group(toks: list[_Tok]) -> list[list[_Tok]]:
    cards: list[list[_Tok]] = []
    cur: list[_Tok] = []
    for t in toks:
        if cur:
            gap = t.start - cur[-1].end
            sent_done = cur[-1].text.endswith(_SENT)
            long_enough = (len(" ".join(x.text for x in cur)) >= 30
                           or cur[-1].end - cur[0].start >= 2.5)
            if gap > SPLIT_GAP or (sent_done and long_enough):
                cards.append(cur)
                cur = []
        cur.append(t)
        while len(cur) > 1 and not _fits(cur):
            body = cur[:-1]  # son kelime eklenince sigmadi
            n = len(" ".join(x.text for x in body))
            cands = []
            for i in range(len(body)):
                left = len(" ".join(x.text for x in body[: i + 1]))
                if left >= 0.3 * n or i == len(body) - 1:
                    cands.append((_break_score(cur, i), i))
            _, k = max(cands)
            cards.append(cur[: k + 1])
            cur = cur[k + 1:]
    if cur:
        cards.append(cur)
    return cards


def _finalize_times(cues: list[Cue]) -> None:
    cues.sort(key=lambda c: c.start)
    for i, c in enumerate(cues):
        chars = len(" ".join(c.lines))
        need = max(MIN_DUR, chars / MAX_CPS)
        end = max(c.end, c.start + min(need, MAX_DUR))
        if i + 1 < len(cues):
            end = min(end, cues[i + 1].start - MIN_GAP)
        c.end = min(max(end, c.end), c.start + MAX_DUR)  # uzun ses olayı kartı da 7 sn'yi geçmez
        if i + 1 < len(cues) and c.end > cues[i + 1].start - MIN_GAP:
            c.end = max(c.start + 0.2, cues[i + 1].start - MIN_GAP)


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return min(a1, b1) - max(a0, b0)


def _add_sounds(cues: list[Cue], events: list[dict]) -> list[Cue]:
    extra: list[Cue] = []
    for ev in sorted(events, key=lambda e: e["start"]):
        s, e, lab = float(ev["start"]), float(ev["end"]), f"[{ev['label']}]"
        best, bo = None, 0.0
        for c in cues:
            o = _overlap(s, e, c.start, c.end)
            if o > bo:
                best, bo = c, o
        if best is None:
            extra.append(Cue(s, max(e, s + MIN_DUR), [lab]))
            continue
        if lab in best.lines[0]:
            continue
        if len(best.lines) == 1:
            if len(lab) + 1 + len(best.lines[0]) > MAX_LINE:
                best.lines = [lab] + best.lines
            else:
                best.lines = [f"{lab} {best.lines[0]}"]
        else:
            # shortcut: 2 satirli kartta etiket birinci satira eklenir, 42'yi asarsa
            # yeniden bolunur; sigmazsa etiket yine de eklenir (ihlal sayilir)
            joined = f"{lab} " + " ".join(best.lines)
            best.lines = split_lines(joined) or [f"{lab} {best.lines[0]}", best.lines[1]]
    out = sorted(cues + extra, key=lambda c: c.start)
    return out


def _name_prefix(lines: list[str], name: str) -> list[str]:
    """Konusmaci degisiminde ilk satira 'AD: ' koyar (SDH aliskanligi: buyuk harfli ad + iki nokta).
    shortcut: tire'li iki konusmacili kartlara ad eklenmez; 42 karaktere sigmazsa ad atlanir."""
    if lines[0].startswith("- "):
        return lines
    return split_lines(f"{name.upper()}: " + " ".join(lines)) or lines


def build_cues(segments: list[dict], sound_events: list[dict] | None = None,
               speaker_names: dict[str, str] | None = None) -> list[Cue]:
    cues: list[Cue] = []
    prev: str | None = None
    for g in _group(_tokens(segments)):
        lines = _layout(g) or [" ".join(t.text for t in g)]
        if speaker_names:
            spks = [t.spk for t in g if t.spk]
            if spks and len(set(spks)) == 1 and spks[0] != prev and speaker_names.get(spks[0]):
                lines = _name_prefix(lines, speaker_names[spks[0]])
            prev = spks[-1] if spks else prev
        cues.append(Cue(g[0].start, g[-1].end, lines))
    _finalize_times(cues)
    if sound_events:
        cues = _add_sounds(cues, sound_events)
        _finalize_times(cues)
    return cues


def fmt_time(t: float) -> str:
    ms = round(max(t, 0) * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(cues: list[Cue], path: str | Path) -> None:
    out = [f"{i}\n{fmt_time(c.start)} --> {fmt_time(c.end)}\n{c.text}\n"
           for i, c in enumerate(cues, 1)]
    Path(path).write_text("\n".join(out), encoding="utf-8")


def violations(cues: list[Cue]) -> dict[str, int]:
    v = {"satir>42": 0, "satir>2": 0, "sure<1": 0, "sure>7": 0, "cps>17.5": 0, "cakisma": 0}
    for i, c in enumerate(cues):
        v["satir>42"] += any(len(ln) > MAX_LINE for ln in c.lines)
        v["satir>2"] += len(c.lines) > MAX_LINES
        d = c.end - c.start
        v["sure<1"] += d < MIN_DUR - 1e-6
        v["sure>7"] += d > MAX_DUR + 1e-6
        v["cps>17.5"] += len(" ".join(c.lines)) / d > MAX_CPS + 0.5
        if i + 1 < len(cues):
            v["cakisma"] += c.end > cues[i + 1].start + 1e-6
    return v


def load_json(path: str | Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
