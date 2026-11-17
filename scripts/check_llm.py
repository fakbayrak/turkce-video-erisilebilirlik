"""Anahtarı dolu her sağlayıcıya kısa bir metin (ve görseli destekliyorsa görsel) isteği gönderir.
Kullanım: python scripts/check_llm.py [--image yol.jpg] [--no-cache]"""
import argparse
import os

from tvacc.llm import _CONFIG, chat

ap = argparse.ArgumentParser()
ap.add_argument("--image", help="Görsel testi için bir kare (jpg/png)")
ap.add_argument("--no-cache", action="store_true")
args = ap.parse_args()

for name, cfg in _CONFIG.items():
    if not os.getenv(cfg["key_env"]):
        print(f"{name:9} atlandı (anahtar boş)")
        continue
    try:
        out = chat(name, [{"role": "user", "content": "Tek cümleyle Türkçe selam ver."}], use_cache=not args.no_cache)
        print(f"{name:9} metin OK: {out.strip()[:80]}")
        if args.image and cfg["vision_model"]:
            msg = [{"role": "user", "content": "Bu karede ne görüyorsun? Tek cümle, Türkçe."}]
            out = chat(name, msg, images=[args.image], use_cache=not args.no_cache)
            print(f"{name:9} görsel OK: {out.strip()[:120]}")
    except Exception as e:
        print(f"{name:9} HATA: {type(e).__name__}: {str(e)[:150]}")
