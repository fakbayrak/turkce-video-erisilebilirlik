# Kalite düzeltmeleri, yapım seçimi ve TTS karşılaştırması (2026-11-17)

Onaylandı: kullanıcı, 2026-11-17. Gerekçe: ilk betimlemeli video beğenilmedi (önemli anlar kaçtı, ses yapay, sitcom'da boşluk az).
Görevler: #2 (yapım), #14 (TTS seçimi), #12/#13'e geri dönüş.

## Araştırma (3 paralel worker ajanı, salt web araştırması)
1. Yapım adayları: Türkçe, yasal erişilebilir, sessiz/görsel sahnesi bol.
2. Bulut TTS: Türkçe destek, ücretsiz kota, küçük ücretli planlar.
3. Yerel TTS: 8 GB GPU'da çalışan Türkçe modeller.

## A. Yapım seçimi (#2)
- `find_gaps.py` çıktısına boşluk oranı (>=2 sn boşlukların toplam süreye oranı).
- Her adaydan 3 dk klip -> transkript + boşluk; tablo; seçim kullanıcıda. Akademik kullanım, paylaşım yok.

## B. TTS karşılaştırması
- Kullanıcı bulut anahtarlarını alır; yerel modeller kurulur.
- Aynı 4 cümle, kodlu (A, B, C...) dosyalar, ayrı anahtar dosyası; kör dinleme. Kazanan `tts.py`'ye motor olarak eklenir.

## C. Betimleme içeriği
- İstem: görünür yüz ifadeleri/tepkiler serbest, olay örgüsü önceliği; iç dünya tahmini yasak.
- Kare penceresi önceki replikten itibaren (en çok 3 sn geri).
- Hece sınırı doğrudan VLM'e; DeepSeek kısaltma yalnız aşımda yedek.
- Değerlendirme: yeni yapım + Çocuklar Duymasın ("bababa", kızgın bakış yakalandı mı).

#14 Devam ediyor; #2 yapım seçilince Tamamlandı.
