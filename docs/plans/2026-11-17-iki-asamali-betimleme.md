# İki aşamalı betimleme ve ölçülebilir değerlendirme (2026-11-17)

Onaylandı: kullanıcı, 2026-11-17. Gerekçe: Sivas geliştirme klibinde olaylar kaçtı (inek, bahçeden ot alma), özellik halüsinasyonu ("sakallı"), gereksiz ifadeler; istemler tek klibe göre ayarlanıyordu.

## 0. Veri bölme
- Geliştirme (dev): Sivas 15:00-18:00, Çocuklar Duymasın klibi. Ayar yalnız burada.
- Test (held-out): Sivas başka bölüm (ör. 50:00), Bavul, Teamül, + farklı türde bir yapım. Yalnız sonda ölçülür.
- `data/annotations/splits.json`.

## 1. Ölçüm (önce)
- Referans olay listesi: `data/annotations/<klip>.events.json` (kullanıcı yazdı, Claude düzenledi).
- `scripts/evaluate_ad.py`:
  - Olay yakalama: LLM hakem, her referans olay için tam/kısmi/yok; skor = (tam + 0,5 kısmi) / N.
  - Halüsinasyon: hakem VLM her betimlemeyi ilgili zaman aralığının kareleriyle karşılaştırır; iddia başına desteklenen/çelişen; çelişen sayısı ve kesinlik.
  - Sığma ve çakışma (mevcut).
- Hakem, üretici modellerden farklı olur (varsayılan Gemini).

## 2. İki aşamalı hat (AutoAD-Zero tarzı)
- Aşama 1, olay günlüğü: VLM klibi pencereler halinde saniyede ~1 kareyle (zaman damgalı) görür; zaman damgalı olay listesi üretir, uzunluk sınırı yok.
- Aşama 2, betimleme yazımı: LLM tüm olay günlüğü + zaman damgalı diyalog + boşluklar (hece sınırıyla) alır; her boşluk için son betimlemeden beri olanların en önemlisini yazar, tekrar etmez, kişileri tutarlı adlandırır. Sığmayan olursa mevcut fit yedeği.

## 3. VLM karşılaştırması
- Aşama 1: Qwen3-VL ve Gemini (doğrudan video). Aynı aşama 2 ve aynı ölçüm. Hakem çakışması için çapraz hakem.

Sıra: 1 -> 2 -> 3. Her değişiklik dev metrikleriyle kıyaslanır.

## Uygulama notları ve plandan sapmalar (2026-11-17)
- Aşama 2 değişti (sapma, kullanıcıya bildirildi): LLM'e "en önemlisini seç" demek işe yaramadı (DeepSeek önem sırasına uymuyor, heceyi sayamıyor). Yeni düzen:
  sınıflandır (LLM, olay başına 0-4 önem sınıfı) -> seç (kod: boşluk başına önem sırası, 1-3. sınıf anlatılana dek en çok 45 sn devreder, boşlukta en çok 1 küçük hareket) -> çevir (LLM, olay başına tek cümle) -> bütçeyi aşan cümleye fit -> sığanları sırayla paketle.
- Aşama 1 istemi: dudak hareketi/altyazı olay sayılmaz; çekim değişince emin değilse yeni kişi kimliği; sakal/bıyık yalnız yakın ve netse.
- Referanslar: zaman damgalı, önem etiketli taslaklar alt ajanlarla hazırlandı (`*.events.draft.json`), kullanıcı onayı bekliyor. Ölçüm önemli olaylar için ayrı skor verir.
- Halüsinasyon penceresi, betimlenen olayların zamanına göre genişletildi (devreden olaylarda yanlış "çelişiyor" önlenir).
- `data/annotations/splits.json`: dev = Sivas 900, Çocuklar Duymasın; test = Sivas 3000, Bavul, Teamül.
