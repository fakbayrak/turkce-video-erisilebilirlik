"""_mix.mp4 + 3 sn başlık kartı + üstte adlı altyazı (yakılmış). SRT 3 sn kaydırılır. Proje kökünden çalıştırın."""
import re, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
clip = "sivas_bzOjtoGhtqM_900"; D = Path("demo"); SH = 3.0
srt = D / f"demo_{clip}.srt"
def kay(m):
    t = (int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])) + int(m[4]) / 1000 + SH
    h, r = divmod(round(t * 1000), 3600000); mi, r = divmod(r, 60000); s, ms = divmod(r, 1000)
    return f"{h:02d}:{mi:02d}:{s:02d},{ms:03d}"
txt = srt.read_text(encoding="utf-8")
if "KAYDIRILDI" not in txt[:0]:  # idempotent değil: make_demo_tam.py her seferinde taze srt yazar
    txt = re.sub(r"(\d+):(\d+):(\d+),(\d+)", kay, txt)
srt.write_text(txt, encoding="utf-8")
img = Image.new("RGB", (854, 428)); d = ImageDraw.Draw(img)
f = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 30); f2 = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 22)
for y, t, ft in [(185, "Türkçe Video Erişilebilirlik Sistemi", f), (240, "otomatik sesli betimleme + ayrıntılı altyazı (demo)", f2)]:
    d.text((427, y), t, font=ft, fill="white", anchor="mm")
img.save(D / "_title.png")
style = "FontName=Arial,FontSize=16,Alignment=6,MarginV=6,Outline=1.5"
fc = (f"[0:v]fps=24,format=yuv420p,setsar=1[tv];[2:v]format=yuv420p,setsar=1[mv];[tv][mv]concat=n=2:v=1:a=0,"
      f"subtitles={srt.as_posix()}:force_style='{style}'[v];"
      "[1:a][2:a:0]concat=n=2:v=0:a=1[a0];[1:a][2:a:1]concat=n=2:v=0:a=1[a1]")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", "3", "-i", str(D / "_title.png"),
    "-f", "lavfi", "-t", "3", "-i", "anullsrc=r=48000:cl=stereo", "-i", str(D / "_mix.mp4"),
    "-filter_complex", fc, "-map", "[v]", "-map", "[a0]", "-map", "[a1]", "-c:v", "libx264", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
    "-metadata:s:a:0", "language=tur", "-metadata:s:a:0", "title=Sesli betimlemeli",
    "-metadata:s:a:1", "language=tur", "-metadata:s:a:1", "title=Orijinal", "-disposition:a:0", "default", "-disposition:a:1", "0",
    str(D / f"demo_{clip}.mp4")], check=True)
