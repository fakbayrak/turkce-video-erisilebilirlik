"""Demonun ilk sürümü (fit çıktısından); teslim edilen demo make_demo_tam.py ile üretildi. Proje kökünden çalıştırın."""
import json, sys
from pathlib import Path
sys.path.insert(0, "src")
from tvacc.mix import render, voice_gaps
from tvacc.subtitles import build_cues, load_json, write_srt

clip = "sivas_bzOjtoGhtqM_900"
I = Path("data/interim"); D = Path("demo"); D.mkdir(exist_ok=True)
fit = json.loads((I / f"{clip}.fit.2v5-gemini-3.1-pro-preview.deepseek-chat.json").read_text(encoding="utf-8"))
clips = voice_gaps(fit["gaps"], D / "ad_audio", "eleven", "kadin")
for c in clips:
    print(c["id"], c["at"], c["duration"], c["available"], c["rate"], c["placed"], c["text"])
render(f"data/raw/{clip}.mp4", clips, D / "_mix.mp4")
tr = load_json(I / f"{clip}.json"); segs = tr["segments"] if isinstance(tr, dict) else tr
sp = json.loads((I / f"{clip}.speakers_named.json").read_text(encoding="utf-8"))["konusmacilar"]
names = {k: v["ad"] for k, v in sp.items() if v.get("ad")}
cues = build_cues(segs, load_json(I / f"{clip}.sounds.json"), names)
write_srt(cues, D / f"demo_{clip}.srt")
with open(D / f"demo_{clip}_betimleme.txt", "w", encoding="utf-8") as f:
    for c in clips:
        m, s = divmod(c["at"] + 3, 60)  # +3 sn başlık kartı
        f.write(f"[{int(m):02d}:{s:05.2f}] {c['text']}" + ("" if c["placed"] else "  (YERLEŞMEDİ)") + "\n")
json.dump(clips, open(D / "clips.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
