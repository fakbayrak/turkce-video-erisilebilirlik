"""Örnek betimleme cümlesini iki TTS motoruyla seslendirir, sürelerini yazdırır."""
import sys

from tvacc.tts import synthesize

TEXT = "Haluk masanın başına oturur, Meltem tabakları dağıtırken çocuklar sessizce ona bakar."
OUT = "data/interim/tts_demo"

for engine, voice in (("edge", "kadin"), ("edge", "erkek"), ("piper", "")):
    for rate in (1.0, 1.25):
        path = f"{OUT}/{engine}_{voice or 'dfki'}_{rate}.wav"
        try:
            d = synthesize(TEXT, path, engine=engine, voice=voice or "kadin", rate=rate)
            print(f"{engine:6} {voice or 'dfki':6} hız {rate:<4} -> {d:5.2f} sn  {path}")
        except Exception as e:  # motor çalışmazsa diğerini yine dene
            print(f"{engine:6} {voice or 'dfki':6} hız {rate:<4} -> HATA: {e!r}", file=sys.stderr)
