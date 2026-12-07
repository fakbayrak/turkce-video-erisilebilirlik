# Betimleme düzeltme 2 (KAPI 1 sonrası kullanıcı geri bildirimi)

Onay: 2026-12-07. KAPI 1 (#22) geçti; bu tur S3'ten (#25) önce yapılır.
Girdi: kullanıcının yerdekiler_180 için 11 maddesi → `data/annotations/yerdekiler_huqBz7K8REQ_180.kontrol.json`.
Kök neden dağılımı: görsel model 5, yazar 5, tasarım (zamanlama) 1.

1. **Zamanlama** (`two_stage.py`, betimleme): betimleme anlattığı ilk olayın zamanında başlar
   (`max(boşluk başı, ilk olay zamanı)`), kapasite kalan süreye göre yeniden hesaplanır. Erken anlatım biter.
2. **Görsel model video girdisi** (yeni `src/tvacc/video_events.py` + deneme betiği, betimleme):
   Vertex Gemini'ye kare dizisi yerine video parçası. Önce deneme: yerdekiler_180'de kare vs video olay günlüğü,
   kontrol listesindeki görsel maddelere (bıçaklama, kelepçe, tepe, simitlere bakış, kendi yemesi) göre karşılaştır.
   İstem: hikâyeyi değiştiren olaylar (suç, şiddet, polis, mekân/yükseklik) öncelikli. Kota: Vertex ≤10 çağrı.
3. **Yazar istemi** (`two_stage.py` write_descriptions, betimleme): farklı kişileri birleştirme, önceki boşlukta
   anlatılanı tekrarlama, alıcı/nesneyi düşürme, kritik olayı atma; diyalogdaki hitaptan ilişki (Baba! → babası/oğlu).
   #42 (M2) kısmen öne çekilir.
4. **Ölçüm**: kontrol listesi önce/sonra (çözülen madde sayısı) + Sivas dev `evaluate_ad.py` olay yakalama düşmemeli.
   ElevenLabs yalnız kullanıcı onayından sonra (~1k karakter).

## Durum
- [x] 1 Zamanlama: başlangıç = max(boşluk başı, min(ilk olay, boşluk sonu − okuma süresi)), yazar tam kapasiteyle yazar (w4v).
- [x] 2 Video girdisi denemesi: yerdekiler'de kritik olayları (bıçak, kelepçe, kendi yeme) kapattı; Sivas'ta eşit (7,5/10). Öneri: ana yöntem.
- [~] 3 Yazar istemi: hitap ipucu, yazı süzgeci, tekrar önleme eklendi; kontrol listesi w4v 4 çözüldü + 3 kısmen. DeepSeek baba-oğul/tepe/son sahnede yetersiz.
- [ ] 4 Ölçüm ve kullanıcı onayı

## Ek (2026-12-07, onaylı)
- Yazar olarak Gemini 3.1 Pro (Vertex, ≤40 çağrı) yerdekiler w4g denemesi; fit DeepSeek kalır.
- Video günlüğü sıklaştırma (olay ≤ ~5 sn), iki klip, ≤8 Vertex çağrısı → `*.events.video5-*.json`.
  Sonuç: yakalama değişmedi, Sivas'ta dolgu olay → kullanılmıyor (`--dense` kaldı, varsayılan değil).
- Gemini yazar (w4g): kontrol listesi 6+4 (DeepSeek w4v 4+3); özne düşürme ve 1-2 uydurma var.

## Ek 2 (2026-12-07, onaylı): hattı sabitleme
1. Hat: 1. aşama video günlüğü, yazar Gemini 3.1 Pro (Vertex), fit DeepSeek; kare yolu bayrakla kalır.
2. Yazar istemi: özne açık, günlükte olmayan bilgi yok → yerdekiler w5g.
3. Sivas gerileme: evaluate_ad.py, Claude hakemi (olay yakalama + halüsinasyon).
4. Yerdekiler render (ElevenLabs ~1k karakter) → kullanıcı izler.
5. Kontrol listesi Claude hakemiyle tüm sürümlerde puanlanır (`scripts/judge_checklist.py`), w4v/w4g 3 tekrar.
Kota: Vertex ≤70, ElevenLabs ~1k.

## Sonuç (2026-12-08): kullanıcı "başlangıç için yeterli" dedi
Hat: sık video günlüğü + önem işareti (video5o) → Gemini 3.1 Pro yazar (Vertex) → DeepSeek fit; başlangıç olay −0,5 sn,
bütçe kalan süreye göre, <8 hece ise ≤1 sn öne / sonraki boşluğa devret. Yerdekiler w7: hakem 5,3 (KAPI 1 videosu 1,5),
en çok 1,5 sn erken. Rastgelelik: aynı istemle yazar koşuları arası ~1,5–2 puan → karşılaştırmalar en az 2 yazımla.
Hakem: `scripts/judge_checklist.py` (kontrol listesi = gerileme testi).

Açık kalanlar → ilgili görev:
- Ayrı kişiler / "genç adam" belirsizliği → M1 (#33–37), #3 kadro listesi bekleniyor.
- Baba-oğul ilişkisinin her yerde kullanılması → M2 (#42–43).
- Kısa boşlukta telgraf cümle, "yüksek" gibi ayrıntı kaybı → M3 (#38–41).
- Görsel yanılgılar (#4 simit bakışı, #11 son sahne çaresizlik) → #46, #45.
- Okul tabelası TTS süresi tahminden uzun → hece hızı kalibrasyonu (ses).
- Sivas yeni zamanlamayla doğrulanmadı; Sivas halüsinasyon w5d 0,889 / w6 0,75 tek koşu.
