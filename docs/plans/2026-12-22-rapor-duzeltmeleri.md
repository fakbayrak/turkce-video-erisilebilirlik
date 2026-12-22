# Sonuç Raporu Düzeltmeleri (22 Aralık 2026)

Kaynak: raporun depo verisi ve kodla karşılaştırmalı değerlendirmesi. Kapsam: `docs/rapor/sonuc_raporu.md` metni, `scripts/build_report.py` biçimi, Şekil 3'ün başlığı. Yeni deney ve API çağrısı yok; yeni sayılar mevcut dosyalardan hesaplandı. Teknik notlara dokunulmadı.

## Adımlar ve Durum
- [x] 1. Uçtan uca kıyas: "modüler hat önde" hükmü "tek koşuda ayırt edilemedi" olur; "son sürüm" satırı "eski çıktı" diye adlandırılır (3.12, 4.1, 4.2)
- [x] 2. `tam` koşusunun Aşama 1'de kare dizisi kullandığı yazılır (3.6, 3.11, 3.12, 3.14)
- [x] 3. TURNA'nın çalışan hatta bağlı olmadığı ve tam anlam korunumu yazılır (1.1, 3.3, 3.3.7, 3.15, 4.1, 4.2)
- [x] 3b. Ek bulgu: `tam` koşusunda sığdırma hiç devreye girmedi (DeepSeek çağrısı 0); `m3suz` farkı ekran yazılarından gelir, ablasyon M3'ü ölçmez (3.11, 4.1, 4.2)
- [x] 4. "Darboğaz ASR/diarizasyon" iddiası düzeltilir (3.11, 4.1, 4.3, 4.4)
- [x] 5. P2'nin sistem puanları ve ortak 15 boşluk eklenir; hüküm "keşifsel işaret" olur (3.7, 4.1, 4.2)
- [x] 6. SRL tavan yüzdeleri ve referans değişimi üç küme için birlikte verilir (3.8, 4.1)
- [x] 7. "Sızıntı yoktur" cümlesi düzeltilir, yalnız test klipleri sonucu eklenir (4.3)
- [x] 8. Küçük metin düzeltmeleri; tablo numaraları, özet, şekil alt metni, PDF üst verisi, taşan ve bölünen tablolar
- [x] 9. .docx/PDF yeniden üretilir, sayfa sayfa kontrol edilir

## Kapsam dışı (kullanıcı kararı)
P2 dosyasının üst verisi, Drive bağlantısının erişimi, ham JSON'ların depoya eklenmesi, tarih/imza bölümü (`b96bde7`'de bilerek kaldırılmış), commit/push.
