"""Demoyu tam sistem (ablation/tam) betimlemeleriyle yeniden üretir. Kullanım (proje kökünden): python scripts/make_demo_tam.py, ardından scripts/final_demo.py
ElevenLabs karakter üst sınırı BUTCE; aşılırsa çağrı yapılmaz."""
import json, sys
from pathlib import Path
sys.path.insert(0, "src")
import tvacc.mix as mix
from tvacc.subtitles import build_cues, load_json, write_srt

BUTCE = 900
clip = "sivas_bzOjtoGhtqM_900"
I = Path("data/interim"); D = Path("demo"); D.mkdir(exist_ok=True)
gaps = json.loads((I / "ablation/tam" / f"{clip}.json").read_text(encoding="utf-8"))["gaps"]
fit = [{"id": g["gap_id"], "start": g["start"], "end": g["end"], "text": g["betimleme"]} for g in gaps if g["betimleme"]]
toplam = sum(len(g["text"]) for g in fit)
print("toplam karakter:", toplam)
if toplam > BUTCE:
    sys.exit(f"{toplam} > {BUTCE}: çağrı yapılmadı")
harcanan = 0
_syn = mix.synthesize
def sayacli(text, *a, **k):  # yeniden sentez (hız) de karakter harcar; sınırı aşarsa durur
    global harcanan
    harcanan += len(text)
    if harcanan > BUTCE:
        raise RuntimeError(f"karakter sınırı aşılır ({harcanan})")
    return _syn(text, *a, **k)
mix.synthesize = sayacli
clips = mix.voice_gaps(fit, D / "ad_audio_tam", "eleven", "kadin")
print("harcanan karakter:", harcanan)
for c in clips:
    print(c["id"], c["at"], c["duration"], c["available"], c["rate"], c["placed"], c["text"])
mix.render(f"data/raw/{clip}.mp4", clips, D / "_mix.mp4")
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
