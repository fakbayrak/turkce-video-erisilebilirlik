# 2209/A ÜNİVERSİTE ÖĞRENCİLERİ ARAŞTIRMA PROJELERİ DESTEK PROGRAMI — SONUÇ RAPORU

**PROJE BAŞLIĞI:** **Türkçe Video Erişilebilirlik Sistemi: Türk Film ve Dizi Kliplerinden Otomatik Sesli Betimleme ve Ayrıntılı Altyazı Üretimi**

**PROJE YÜRÜTÜCÜSÜNÜN ADI:** Faruk Akbayrak
**DANIŞMANININ ADI:** Özkan Aslan


---

## ÖN GENEL BİLGİLER

| Alan | Bilgi |
|---|---|
| **PROJENİN KONUSU** | Türkçe film ve dizi kliplerinde görme engelliler için sesli betimleme (audio description, AD) ve işitme engelliler için konuşmacı adlı, ses olaylı ayrıntılı altyazının otomatik üretimi; üretilen betimlemelerin konuşma boşluklarına hece tabanlı sıkıştırmayla sığdırılması ve anlamsal rol tabanlı bir metrikle değerlendirilmesi |
| **PROJE YÜRÜTÜCÜSÜNÜN ADI** | Faruk Akbayrak |
| **DANIŞMANIN ADI** | Özkan Aslan |
| **PROJE BAŞLANGIÇ VE BİTİŞ TARİHLERİ** | 16 Kasım 2026 – 22 Aralık 2026 |
| **GitHub deposu** | https://github.com/fakbayrak/turkce-video-erisilebilirlik |

---

## 1. Giriş

**Özet.** Bu proje, Türkçe film ve dizi kliplerinden konuşma boşluklarına sığan sesli betimleme ve konuşmacı adlı ayrıntılı altyazı üreten bir hat kurar; çıktıları insan puanı ve otomatik metriklerle değerlendirir. Veri kümesi beş yapımdan altı klip (16,5 dakika) ve 137 boşluktur; betimleme referanslarının 56'sı insan, 81'i Gemini 3.1 Pro etiketlidir. Hat altı klibin tamamında çalışır. Başlıca sonuçlar şunlardır: (1) İki aşamalı betimleme, iki puanlayıcının ortak puanladığı 15 boşlukta Doğruluk'ta tek aşamalı tabanın üzerindedir; bu keşifsel bir işarettir, kanıt değildir. (2) Damıtılmış TURNA ayrı bir deneyde taşan 49 boşluğun %95,9'unu API çağrısı olmadan sığdırmış, ama anlamı yalnız %28,6'sında tam korumuştur. (3) Karakter adlandırma zayıftır (insan alt kümesinde F1 0,15–0,20); karakter bağlamanın ve diyalog bağlamının betimlemeye katkısı gösterilememiştir. (4) Modüler hat ile uçtan uca çok kipli modeller tek koşuda ayırt edilememiştir. (5) LLM hakemler insan puanının yerini tutmamıştır. Örneklem küçüktür ve hedef kullanıcılarla değerlendirme yapılmamıştır.

### 1.1. Amaç ve kapsam

Görme engelli izleyici, filmde konuşma olmayan anlarda ekranda olup biteni öğrenemez; işiten ama görmeyen kişi için bu boşluğu dolduran anlatıma sesli betimleme denir. İşitme engelli izleyici ise yalnızca konuşmanın değil, ses olaylarının (müzik, kapı sesi, gülme) ve kimin konuştuğunun da bilgisine ihtiyaç duyar. Türkçede her iki erişilebilirlik çıktısı da büyük ölçüde elle ve yüksek maliyetle üretilmektedir.

Bu projenin amacı, Türkçe bir video klibinden aşağıdaki çıktıları otomatik üreten ve bu çıktıların kalitesini ölçülebilir biçimde değerlendiren bir hat kurmaktır:

1. **Sesli betimleme:** Konuşma boşluklarına yerleştirilmiş, Türkçe yazılmış ve sesi sentezlenmiş betimleme; orijinal ses korunur.
2. **Ayrıntılı altyazı:** Birebir diyalog metni, konuşmacı adı ve ses olayı etiketleri içeren SRT dosyası.
3. **Değerlendirme:** Anlamsal rol tabanlı (SRL) bir betimleme metriği, insan puanlaması, puanlayıcılar arası uyuşma ve LLM hakem karşılaştırması.

Çalışmanın üç ana katkısı şunlardır: (i) **M1 karakter bağlama**: yüz kümeleme, kadro fotoğrafı ve diyalogdaki hitap/unvan ipuçlarıyla karakter adlarının betimlemeye taşınması; (ii) **M3 hece tabanlı sıkıştırma**: betimlemenin konuşma boşluğuna hece bütçesiyle sığdırılması ve bunun için TURNA tabanlı küçük bir modelin damıtılması (TURNA ayrı bir deneyde sınanmıştır; çalışan hat sığdırmayı DeepSeek ile yapar, bkz. 3.3.7); (iii) **SRL tabanlı değerlendirme** ile küçük bir veri kümesi. M2 (diyalog bağlamının betimleme isteminde kullanılması) ve uçtan uca çok kipli LLM karşılaştırması tamamlayıcı bileşenlerdir.

Kapsam sınırı: Sistem bir arayüz sunmaz; komut satırından klip bazında çalışır. Veri kümesi altı klipten oluşur (üç geliştirme, üç test). Sonuçlar bu altı klip için geçerlidir; genelleme iddiası yoktur.

### 1.2. Raporun okunması

Rapor TÜBİTAK 2209-A sonuç raporu başlıklarını izler. Ders kurallarının istediği içerik şu başlıkların altındadır: veri (3.2), yöntem (3.3), uygulama süreci (3.4–3.6), taban yöntemle karşılaştırma ve sonuçlar (3.7–3.12), hata örnekleri (3.13), sınırlılıklar (4.3), planlanan ve gerçekleşen çalışma (3.14), üretken yapay zekâ kullanımı (3.15) ve kaynaklar. Metindeki `#NN` biçimindeki numaralar proje görev listesindeki sıra numaralarıdır.

---

## 2. Proje konusu hakkında kısa bilgi

### 2.1. Problem ve girdi/çıktı

- **Girdi:** Türkçe konuşmalı bir film/dizi klibi (MP4).
- **Çıktı 1:** Betimleme sesi karışmış video (iki ses kanalı: betimlemeli karışım ve orijinal ses) ve her boşluk için metin.
- **Çıktı 2:** Ayrıntılı altyazı (`<klip>.srt` ve konuşmacı adlı `<klip>.named.srt`).
- **Çalışma sınırı:** Betimleme yalnızca diyalog boşluklarına girer; konuşmanın üstüne binmez. Her boşluğun süresi, metnin okunabileceği hece sayısını sınırlar (yaklaşık 5 hece/sn, bkz. 3.3.4).

### 2.2. Neden bir NLP problemi?

Problem yalnızca görüntü anlama değildir; dilsel zorluklar belirleyicidir. (a) Türkçe eklemeli bir dildir; kısa boşluğa sığmak için kelime atmak yerine ekle yoğunlaştırma ve zarf-fiil kullanımı gibi biçimbilimsel stratejiler gerekir. (b) Özne çoğu zaman düşer; bu, kim yaptı sorusunu yüzeyde izlenemez kılar ve "kim, ne yaptı, kime" yapısını ölçen bir metrik gerektirir. (c) Kelime örtüşmesine dayanan metrikler (BLEU), sondan eklemeli ve kısa cümlelerde çöker; Türkçe betimlemede tek bir doğru yanıt da yoktur. (d) Karakter adı çoğu zaman yalnızca diyalogda, hitap ve akrabalık sözcükleriyle ("Baba!") bulunur; bu bilgiyi görüntü modeline taşımak metin işleme gerektirir.

### 2.3. İlgili çalışmalar (kısa)

Film sesli betimlemesinin otomatik üretimi için MAD veri kümesi (Soldan vd., 2022) ve AutoAD serisi (Han vd., 2023a; 2023b; 2024) temel referanslardır; AutoAD-Zero (Xie vd., 2024) eğitimsiz iki aşamalı bir çerçeve sunar ve projedeki iki aşamalı hat ile karakter adlarının görüntüde işaretlenmesi fikrinin esin kaynağıdır. Uçtan uca çok kipli yaklaşım için MTG-AD (Venugopalan vd., 2026, ön baskı) ve Shot-by-Shot (Xie vd., 2025) incelenmiştir. Değerlendirmede anlamsal rol tabanlı yaklaşımlar için MEANT (Lo ve Wu, 2011) ve SPICE (Anderson vd., 2016) temel alınmıştır. İki aşamalı bir yaklaşım olarak Cue2Narrate (Gupta vd., 2026) da ilgili çalışmalar arasındadır. Türkçede ise yakın çalışmalar şunlardır: MSVD-Turkish (Citamak vd., 2021) bir video altyazılama veri kümesidir; Soğukpınar Gül ve Sayar (2026) BLIP ve FLAN-T5 ile metin çıktılı Türkçe video anlatısı üretir. İkisi de zamanlı, boşluğa sığdırılmış ve seslendirilmiş bir sesli betimleme hattı değildir. Bildiğimiz kadarıyla Türkçe için hece bütçeli sığdırmayı, karakter adlandırmayı ve SRL tabanlı değerlendirmeyi aynı hatta toplayan bir çalışma görmedik; bu ifade kapsamlı bir literatür taramasına değil, sınırlı bir taramaya ve yazarın okuma listesine (görev #7) dayanır, kesin bir "ilk" iddiası değildir.

---

## 3. Rapor dönemlerinde yapılan çalışmalar

Çalışma dönemi tek bir rapor dönemidir. Çalışmalar beş sprintte yürütüldü: S1 hazırlık, S2 uçtan uca sürüm (KAPI 1), S3 metrik (KAPI), S4 ana modeller (KAPI 2), S5 doğrulama ve teslim. "KAPI", sprint sonunda bir sonraki aşamaya geçmek için tanımlanmış karar noktasıdır (ör. KAPI 1: sistem bir klipte uçtan uca çalışıyor mu).

### 3.1. Amaç ve araştırma soruları

*Tablo 1: Araştırma soruları ve durumları.*

| Kod | Soru | Durum |
|---|---|---|
| AS1 | Karakter adı kaynağı: yalnız diyalog, yalnız kadro fotoğrafı ya da birleşim; altın girdilerle de | Tamamlandı (bölüm 3.11) |
| AS2 | Diyalog bağlamının betimlemeye etkisi (süre ve kapsam) | Tamamlandı (bölüm 3.11); hipotez desteklenmedi |
| AS3 | Boşluğa sığdırmada büyük LLM ile damıtılmış TURNA | Tamamlandı (bölüm 3.9) |
| AS4 | Otomatik metriklerin insan puanıyla ilişkisi | Tamamlandı (bölüm 3.8) |
| — | Modül çıkarma ablasyonu | Tamamlandı (bölüm 3.11); M1 veya M2'yi çıkarmak referans örtüşmesini düşürmedi |
| — | Uçtan uca çok kipli LLM ile modüler hat | Tamamlandı; insan alt kümesinde kıyas yapıldı (bölüm 3.12) |

### 3.2. Veri

**Klipler.** Beş yapımdan altı klip kullanıldı. Yapımlar ve kliplerin resmî YouTube kanallarından alınması ve veri kullanım koşulları bölüm 3.2.1'de ele alınır.

*Tablo 2: Klipler, kümeleri ve boşluk sayıları.*

| Klip | Yapım | Küme | Boşluk sayısı† |
|---|---|---|---|
| `sivas_bzOjtoGhtqM_900` | Sivas (2014) | geliştirme | 24 |
| `cd_8qpR3Xbqq6A_1416` | Çocuklar Duymasın | geliştirme | 3 |
| `yerdekiler_huqBz7K8REQ_180` | Yerdekiler (kısa film) | geliştirme | 34 |
| `sivas_bzOjtoGhtqM_3000` | Sivas (2014) | test | 26 |
| `bavul_hYKtmYgIqZo_30` | Bavul | test | 23 |
| `teamul_3HFwnZfNlSs_300` | Teamül | test | 27 |

† Uçtan uca karşılaştırmanın boşluk tablosundan (`data/interim/e2e/ozet.md`) alınmıştır; toplam 137. Kliplerin toplam süresi `cd` 90 sn, diğer beş klibin her biri 180 sn (ffprobe); toplam 990 sn (16,5 dk). 

**Veri bölme ve sızıntı önlemi.** Tüm istem, eşik ve model ayarları yalnızca geliştirme kliplerinde yapıldı. Üç test klibinde puanlamaya bakılarak ayar yapılmadı. TURNA eğitim verisi yalnızca geliştirme klipleri üzerinden üretilen betimlemelerden oluşur (kaynak cümleye göre gruplu %90/%10 eğitim/doğrulama bölmesi, kaynak çakışması yok). Test klibi görüntülerinden kadro fotoğrafı kırpılmadı. Bir `reserve` kümesi vardır; kapsam dışıdır.

**Kadro verisi.** Beş yapım için `data/cast/<yapim>/cast.json` oluşturuldu: toplam 35 karakter ve 47 dış kaynaklı tek yüz fotoğrafı (Sivas 11 karakter/11 fotoğraf; Çocuklar Duymasın 9/24; Yerdekiler 2/0; Bavul 3/0; Teamül 10/12). InsightFace ön kontrolünde 0 başarısız kayıt (45 uygun, 2 uyarı). Yerdekiler ve Bavul için dış kaynakta fotoğraf bulunamadığından bu klipler fotoğrafla adlandırılamaz (bölüm 3.13).

**Altın (referans) veri: hibrit insan + gümüş.** Kılavuz (`docs/etiketleme_kilavuzu.md`, v1.0) üç etiket türü tanımlar: referans betimleme (boşluk başına, hece bütçeli), karakter/konuşmacı etiketi (Katman A: konuşma segmenti; Katman B: boşluk), ses olayı etiketi (16 Türkçe etiketlik kapalı küme). Altı klip için 164 konuşma segmenti (4'ü Whisper halüsinasyonu), 137 betimleme boşluğu (25'i betimlenecek bir şey olmayan `(boş)` boşluk) ve 35 ses olayı etiketlendi. **Etiketlemenin tamamı insan tarafından yapılamadı:** `sivas_900` ve `bavul` klipleri tamamen insan (yürütücü) etiketidir; `sivas_3000`'in ilk 7 segmenti ile 6 S3 referans boşluğu ve `teamul`'un 3 S3 referans boşluğu da insan etiketidir. Geri kalan hücreler zaman yetmediği için Gemini 3.1 Pro (Vertex) ile "gümüş" etiket olarak dolduruldu (`docs/plans/2026-12-22-silver-vlm-etiketleme.md`); insan hücrelerine dokunulmadı, her kayıtta `source` alanı (`human` / `silver_vlm`) vardır, gümüş etiketler kılavuz kurallarına göre doğrulandı (hece aşımı, kanonik ad) ancak insan denetiminden geçmedi.

*Tablo 3: Altın verideki insan ve gümüş etiket sayıları.*

| Etiket türü | İnsan | Gümüş (Gemini 3.1 Pro) |
|---|---:|---:|
| Transkript metni ve konuşmacı | 70 | 94 |
| Betimleme metni | 56 | 81 |
| Boşluk karakterleri | 47 | 90 |
| Ses olayı | 13 | 22 |

(Kaynak: `dataset/tvacc-tr-ad-v1/stats.json`.) Ayrıca 19 boşluk için bağımsız ikinci insan referansı vardır (S3). Öz-referans uyarısı: projenin betimleme yazarı ve uçtan uca modellerden biri de Gemini olduğundan, gümüş etiketlere karşı yapılan ölçümler Gemini tabanlı sistemleri kayırabilir; bu rapordaki ana sonuçlar bu nedenle **insan alt kümesinde** verilir, gümüş sonuçlar ayrı ve yalnız bilgi amaçlı sunulur. Ses olayı sekmesi, AST eşiklerinin doğrulanmasında yanlılık oluşmaması için başlangıçta bilerek boş bırakılmıştı.

**Veri kullanım izni ve kişisel veri.** Bkz. 3.2.1.

#### 3.2.1. Veri kullanım izni, telif ve kişisel veri

- Klipler, yapımların resmî olarak yayımlanan YouTube kayıtlarından akademik, ticari olmayan bir değerlendirme için alınmıştır (Sivas için sahibi Kaan Müjdeci'nin resmî kanalı). Videolar GitHub deposuna **yüklenmemiştir**; etiketler videosuz, yalnızca YouTube kimliği ve başlangıç saniyesiyle birlikte `tvacc-tr-ad-v1` veri paketi olarak GitHub deposundaki `dataset/` klasöründe paylaşılır (6 klip, 990 sn, 164 segment, 137 boşluk, 35 ses olayı; CC BY-NC 4.0; atıf: Akbayrak, 2026). Videoların indirme komutları pakette verilmiştir; kadro fotoğrafları pakette yoktur.
- Kadro fotoğrafları basın ve dış kaynaklardan toplanmış olup depoya girmez (`.gitignore`); yalnızca `cast.json` (ad, oyuncu, hitaplar, görünüm notu) depoda yer alır. Fotoğraflar yalnızca yüz kümelerini adlandırmak için yerelde kullanıldı.
- Kişisel veri: Çalışma oyuncuların ve yapım ekibinin herkese açık görüntülerini işler; yüz vektörleri yerelde hesaplanır ve depoya konmaz. Üçüncü kişilerden toplanan tek veri insan puanlamasıdır (bir ikinci puanlayıcı); puanlayıcı kimliği raporda adla anılmaz, yalnızca "P2" denir. Yürütücü ve ikinci puanlayıcı ile yapılan puanlama için etik kurul gerekmediği ders sorumlusundan teyit edilmiştir (görev #5).
- Küçük kullanıcı değerlendirmesi (görev #48) yapılmamıştır: dışarıdan katılımcı bulmak ve oturumları yürütmek için süre yetmemiştir (proje etik kurul onayı gerektirmemektedir). Bu nedenle bu raporda kullanıcıdan toplanmış veri yoktur.
- Kullanılan tüm yazılım araçları açık kaynak veya hizmet sağlayıcının şartlarına uygun ücretli API'lerdir (görev #4).

### 3.3. Yöntem

Genel akış Şekil 1'dedir.

Şekil 1, sistemin modül yapısını ve hatlar arası bağları gösterir. Şekil başvuru belgesindeki tasarımdır; sıkıştırma kutusundaki TURNA çalışan hatta bağlanmamıştır, sığdırmayı DeepSeek yapar (bölüm 3.3.7). Kaynak: `docs/basvuru/sistem_mimarisi.png`.

![Şekil 1: Sistem mimarisi. Video, sol kolonda boşluk tespiti, karakter bağlama, sahne betimleme, uzunluk kontrollü sıkıştırma, sesli betimleme ve SRL değerlendirmesine; sağ kolonda konuşma tanıma, özel isim düzeltme, ses olayı etiketleme ve ayrıntılı altyazıya akar. Kesikli oklar iki hat arasındaki diyalog bağlarını (isimler, diyalog bağlamı, konuşmacı adları) gösterir. Mavi kutular ana araştırma katkılarıdır.](../basvuru/sistem_mimarisi.png)

#### 3.3.1. Konuşma tanıma ve konuşmacı ayrımı

WhisperX (Bain vd., 2023; Whisper: Radford vd., 2023) ile kelime düzeyinde zaman damgalı transkript, pyannote (Bredin vd., 2020) ile konuşmacı ayrımı üretilir (`scripts/transcribe.py`). Whisper sessizlikte "abone ol" gibi eğitim verisinden öğrenilmiş uydurma satırlar üretebildiği için bilinen kalıp listesi ve düşük güvenli, konuşmacısız segment süzgeci kullanılır (KAPI 1 bulgusu). Konuşmacı ayrımı bazı klipte zayıftır: `sivas_900` ve `teamul` aşırı bölünür, `sivas_3000` tek konuşmacı çıkarır; bu durum boşluk tespitini etkilemez fakat konuşmacı adlarını etkiler.

#### 3.3.2. Boşluk tespiti

`src/tvacc/gaps.py`: Kelime zamanlarından konuşma blokları (0,3 sn'den kısa duraklamalar birleştirilir), tümleyeni boşluk adayıdır. Her boşluğa PySceneDetect sahne kesimleri ve önceki/sonraki konuşma eklenir. Boşluk eşiği 1,0–1,5 sn aralığında çalıştırıldı (KAPI 1 klibinde ≥1,5 sn; test kliplerinin boşluk kümesinde ≥1 sn).

#### 3.3.3. Ses olayı etiketleme

`src/tvacc/audio_events.py`: AudioSet (Gemmeke vd., 2017) üzerinde eğitilmiş Audio Spectrogram Transformer (AST; Gong vd., 2021) 1 sn'lik pencerelerde çalışır; sonuçlar kapalı bir Türkçe etiket kümesine eşlenir. Küme müzik, kapı, yağmur, gülme, bağırma ve fısıltının da olduğu 16 etiketten oluşur. Başarım düşüktür: testte F1 0,21'dir (bölüm 3.11), bağırma ve fısıltı skorları da düşüktür (bölüm 4.3). Altyazıda etiketler köşeli parantezle gösterilir.

#### 3.3.4. İki aşamalı sahne betimleme

(`src/tvacc/two_stage.py`, `describe.py`, `video_events.py`) AutoAD-Zero'ya benzer iki aşamalıdır:

1. **Aşama 1, olay günlüğü:** Görsel-dil modeli (VLM; Qwen3-VL: Bai vd., 2025; Gemini 3.1 Pro: Google DeepMind, 2026) klibi zaman damgalı, kişi kimlikli olay listesine dönüştürür. Dört varyant denendi: kare dizisi, video parçası, sıklaştırılmış video günlüğü ve önem işaretli sık video günlüğü (`video5o`). Ekranda okunabilir yazı ayrı olay olur; yabancı dil altyazısı (duyulan diyalogun çevirisi) kod süzgeciyle atılır.
2. **Aşama 2, betimleme yazımı:** Bir LLM yazar, önceki boşluğun sonundan bu boşluğun sonuna kadar olan olayları zaman sırasıyla en çok iki cümleye özetler; tekrar etmez, günlükte olmayan bilgi eklemez; yeni bir şey yoksa boş bırakır. Başlangıç zamanı, anlatılan ilk olayın zamanına göre ayarlanır.

Kapasite hesabı: boşluk süresi × yaklaşık 5 hece/sn (Edge TTS ölçümü: 6,2 sn'de 31 hece); hece sayısı ünlü sayısıyla bulunur (`gaps.py`; rakamlar okunuşa çevrilir, ünlüsüz büyük harf kısaltmalar harf harf sayılır).

Plandan sapma: Aşama 2'de ilk tasarım LLM'e "en önemli olayı seç" demekti; DeepSeek önem sırasına uymadı ve heceyi sayamadı. Bunun yerine önem sınıflandırması, kod ile seçim, tek cümle çeviri ve fit adımları kullanıldı; sonra (1 Aralık) "boşluk başına tek özet" tasarımına geçildi.

#### 3.3.5. M1: karakter bağlama

- **Yüz kümeleme** (`faces.py`, `cluster_faces.py`): InsightFace `buffalo_l` (ArcFace tabanlı; Deng vd., 2019), 2 kare/sn; kümeler kadro fotoğraflarıyla eşlenir.
- **Diyalogdan adlandırma** (`naming.py`): Türkçe hitap, akrabalık/unvan ifadeleri, kadro sözlüğü ve konuşma sırasından kural tabanlı SPEAKER → ad eşlemesi; LLM çağrısı yoktur.
- **Görsel işaretleme** (`describe.py`, legend modu): AutoAD-Zero tarzı; yüz kutusu ve adın çizildiği kare VLM'e verilir.
- **Aktif konuşmacı** (`active_speaker.py`, `name_speakers.py`): konuşma anında ekranda tek yüz varsa konuşmacı o kişidir; SPEAKER↔küme oy birliğiyle bağlanır. Ad önceliği fotoğraf > diyalog; diyalog adı kümeye aktarılır. Sonuç, adlı altyazıdır (`"AD: ..."`).

#### 3.3.6. M2: diyalog bağlamı

`two_stage.py --context yok|yakin|genis` ile diyalog, yazar istemine bağlam olarak verilir; `--named-dialogue` SPEAKER kodları yerine M1 adlarını kullanır ve "karakter adı yazma" kuralını gevşetir; `--mark-faces` işaretli kareyi Aşama 1'e bağlar. Varsayılan `yakin`dir.

#### 3.3.7. M3: hece tabanlı sıkıştırma

Betimleme boşluk hece bütçesini aşarsa kısaltılır. Dört yöntem karşılaştırılır:

1. `tts_only`: metin değişmez; TTS 1,0–1,2× hızlandırılır.
2. `llm_fit` (taban): DeepSeek (`deepseek-chat`) hedef hece sayısına kısaltır; sayaç ölçer, aşarsa en çok 2 yeniden deneme.
3. `llm_best_of_n` (taban): tek çağrıda 5 aday; sığan en uzun aday seçilir.
4. `turna_m3`: TURNA (Uludoğan vd., 2024; 1,1 milyar parametre) LoRA (Hu vd., 2022) ile ince ayarlanmıştır (bf16, r=16, EOS düzeltmeli); yerel çalışır, API çağrısı yoktur. Eğitim verisi: DeepSeek ile üretilmiş hece etiketli sentetik sıkıştırma çiftleri (1347 çift; geçerli 1174; süzüldükten sonra 891; 797 eğitim/94 doğrulama).

Çalışan hat 2. yöntemi (DeepSeek) kullanır ve yalnız hece hedefini aşan metni kısaltır. `turna_m3` hatta bağlanmamıştır; yalnız AS3 deneyinde (bölüm 3.9) ölçülmüştür.

#### 3.3.8. Seslendirme ve yerleştirme

`tts.py`, `mix.py`: Seslendirme ElevenLabs `multilingual_v2` (ses: İrem; kör dinlemeyle seçildi) ile yapılır; yerel yedek yazgi-tts'tir; geliştirme ve ölçümlerde ücretsiz Edge TTS kullanılır. Önce 1,0× seslendirilir, boşluktan uzunsa gereken hıza (en çok 1,25×) çıkılır; yine sığmazsa yerleştirilmez. Ses zamanlaması boşluk başı + 0,1 sn'dir; betimleme süresince orijinal ses yaklaşık −10 dB'e indirilir (ducking). Çakışma, ses etkinliği (VAD) ile denetlenir.

#### 3.3.9. Ayrıntılı altyazı

`subtitles.py`: birebir metin, en çok 42 karakter ve 2 satır, 1–7 sn süre, en çok 17 karakter/sn okuma hızı; ses olayı etiketleri; konuşmacı adı M1'den.

#### 3.3.10. Değerlendirme yöntemi

- **İnsan puanlaması:** Üç boyut (1–5): Doğruluk, Önem, Anlaşılırlık + boşluk başına "En iyi" (A/B/C). Rubrik: `docs/s3_puanlama_rubrigi.md`. Zamanlama boyutu ön denemede tavan etkisi (her satırda 5) gösterdiği için insan rubriğinden çıkarıldı, otomatik ölçülür.
- **Uyuşma:** Krippendorff α (sıralı; Krippendorff, 2011), kabul eşiği 0,67.
- **SRL metriği** (`srl.py`, `srl_metric.py`): DeepSeek ile her cümleden yüklem–rol JSON'u (özne, nesne, yer, zaman, olumsuzluk, düşen özne); çerçeve eşleşmesi yüklem×(0,5+0,5·rol), yüklem eşlemesi karakter 3-gram benzerliği (V0), olumsuzluk farkı sıfırlanır. Ön kayıtlı V2 (gömme tabanlı yüklem eşlemesi) denendi ve reddedildi (bölüm 3.8).
- **Referans tabanlı metrikler:** BLEU-4 (Papineni vd., 2002), chrF3 (Popović, 2015), BERTScore (Zhang vd., 2020; BERTurk katman 9, Schweter, 2020).
- **Olay yakalama ve halüsinasyon:** Referans olay listesine karşı hakem; iddia bazlı görsel kesinlik = destek/(destek+çelişen).
- **LLM hakem paneli:** Gemini (video gören), Qwen-VL, Claude; insan sayılmaz.
- **İstatistik:** Spearman korelasyonu, kısmi korelasyon, boşluk kümelemeli bootstrap (B=10 000), McNemar (McNemar, 1947), eşleştirilmiş bootstrap ve Wilcoxon.

---

### 3.4. S1 Hazırlık

Ortam kuruldu (WhisperX, pyannote, InsightFace, edge-tts + Piper, OpenAI uyumlu LLM istemcisi). Ana yapım olarak Sivas (2014) seçildi: yedi aday klip boşluk oranı bakımından taranmış, Sivas'ın boşluk oranı %55–79 bulunmuştur. Telif/lisans kontrolü yapıldı, etik kurul gerekmediği teyit edildi. Proje belgesi v2 hazırlandı (ilgili çalışmalar, tek tanımlı katkılar, yeniden çizilen diyagramlar). Planlanan Engelsiz Filmler Festivali'ne başvuru kapsam dışı bırakıldı.

![Şekil 2: `cd` klibinde 0–78 sn zaman çizelgesi: altyazı kartları, diyalog, boşluklar ve yerleştirilen (sığdırılmış) betimlemeler.](sekiller/ornek_giris_cikis.png)

Şekil 2, sistemin örnek giriş–çıkışını gösterir: diyalog boşluklarına yerleşen betimlemeler ve konuşmacı adlı altyazı. Kaynak: `data/interim/cd_8qpR3Xbqq6A_1416.{json,gaps.json,named.srt}`, `fit.qwen3-vl-plus.deepseek-chat.json`.

### 3.5. S2 Uçtan uca sürüm ve KAPI 1

Altı bileşen (transkript, boşluk, taban betimleme, hece sığdırma, TTS yerleştirme, altyazı) sırayla kuruldu. KAPI 1 denemesi `yerdekiler` klibinde tek komutla çalıştırıldı:

*Tablo 4: KAPI 1 denemesinin adımları ve süreleri (`yerdekiler`).*

| Adım | Süre (sn) | Sonuç |
|---|---:|---|
| Transkript (WhisperX + pyannote) | 274,8 | 6 segment, 20 konuşma bölgesi |
| Ses olayı (AST) | 23,0 | 5 olay |
| Boşluk | 6,1 | 34 boşluk, oran %86 |
| Betimleme (2 aşama) | 270,2 | 32 betimleme, 2 boşluk boş |
| Sığdırma | 6,6 | 31/32 sığdı |
| Render (ElevenLabs) | 35,9 | 32/32 yerleşti, çakışma yok |
| **Toplam** | **616,9** | 3 dk video ≈ 10 dk işlem |

Teknik ölçütlerin hepsi karşılandı. Ancak kullanıcı (yazar) videoyu izleyince 11 kalite maddesi buldu; bunlar bir düzeltme turuna girdi (bölüm 3.6). Başlangıçta da ilk betimlemeli video beğenilmemişti: önemli anlar kaçmış, ses yapay bulunmuş, boşluğu az olan türde (sitcom) betimleme yetersiz kalmıştı. Bu üç bulgu yapım seçimini (daha çok boşluklu yapım), TTS karşılaştırmasını ve betimleme istemini değiştirdi.

**TTS seçimi.** Aynı dört cümle kodlanmış dosyalarla kör dinlendi; ElevenLabs ana, yerel yazgi-tts yedek seçildi. Plan ilk aşamada Edge `tr-TR-EmelNeural` idi; ölçümler için Edge korunmuştur.

### 3.6. Betimleme yönteminin yinelemeli geliştirilmesi (KAPI 1 sonrası)

Kök neden analizi 11 maddede görsel model 5, yazar 5, tasarım (zamanlama) 1 olarak dağıldı. Alınan kararlar:

*Tablo 5: KAPI 1 sonrasında alınan kararlar.*

| Karar | Gerekçe / sonuç |
|---|---|
| Boşluk başına tek özet; devretme ≤10 sn; hece hedefi kapasitenin %70'i | Olaylar geç ve sırasız anlatılıyordu |
| Görsel girdi: kare yerine video parçası | `yerdekiler`'de kritik olayları (bıçak, kelepçe) kapattı; Sivas'ta eşit (7,5/10) |
| Sıklaştırılmış video günlüğü (`--dense`) | Yakalama değişmedi, Sivas'ta dolgu olay üretti; varsayılan yapılmadı |
| Yazar: DeepSeek yerine Gemini 3.1 Pro (Vertex) | Kontrol listesi 6+4 çözüm (DeepSeek 4+3); ancak özne düşürme ve 1–2 uydurma |
| Aynı istemle yazar koşuları arası fark | Yaklaşık 1,5–2 puan; bu yüzden karşılaştırmalar en az 2 yazımla |
| Hakem: Claude (Sonnet) kare ızgarası | Qwen iddiaların %85'ine "belirsiz" dedi; Gemini yazar olduğundan hakem olamaz |

Yazar seçiminde (Sivas olay yakalama, tek koşu): DeepSeek dört koşuda 0,55–0,70 (ort. 0,64); Gemini 3.1 Pro 0,60; Claude 0,55; Qwen 0,50; GLM-5.2 0,55; Kimi-K3 0,50; DeepSeek-V4-Pro 0,50 (metne `K1`/`K13` kimliklerini sızdırdı). GLM-5.3 kullanılamadı (düşünme kapatılamıyor, 16k sınırında yanıt kesiliyor). Yerdekiler kontrol listesi hakem puanı KAPI 1 videosunda 1,5 iken son hatta 5,3'tür (w7). Bu puanlar tek koşu ve tek yazar–hakem düzeneğidir; kesin üstünlük göstermez.

Son hat (2026-12-08, "başlangıç için yeterli"): sık video günlüğü + önem işareti → Gemini 3.1 Pro yazar (Vertex) → DeepSeek fit. Bu, bölüm 3.7'deki S2 (güncel) sistemidir. Ablasyonda ve uçtan uca kıyasta kullanılan `tam` koşusu ise Aşama 1'de video günlüğü yerine kare dizisi kullanır (bölüm 3.11).

### 3.7. S3: Metrik ve insan değerlendirmesi

Ayrıntı: `docs/rapor/s3_insan_degerlendirme.md`.

**Düzen.** Üç test klibinde (76 boşluk) üç sistem karşılaştırıldı: **S0 taban** (tek aşamalı betimleme, Qwen3-VL-Plus), **S1 ara** (Gemini 3.1 Pro ile kare günlüğü + DeepSeek yazar), **S2 güncel** (Gemini 3.1 Pro ile sık video günlüğü + önem + Gemini yazar). 76×3 = 228 satır, sistem adı gizli, karışık sıra.

**İnsan puanlaması: plan ve gerçekleşen.** Plan: tüm 228 satırı birinci puanlayıcı olarak proje yürütücüsü (bundan sonra "yürütücü"; kendi sistemlerini puanladığı için yanlılık riski vardır, bkz. 4.3), ikinci kişi 20+25 boşluğu puanlayacaktı. Gerçekleşen: 21 satırlık ön denemeden sonra iki kural netleştirildi (tamamen yanlış cümlede Önem 1; Anlaşılırlık yalnız dil/açıklık). Yürütücü zaman kısıtıyla 36 satırda (12 boşluk: Bavul 8, Sivas 4) durdu; asıl puanlamada Teamül'de insan puanı yoktur (ön denemede 3 Teamül boşluğu puanlanmıştır). İkinci puanlayıcı Bavul'dan 24 satırı puanladı. Kalan satırlar yalnızca LLM paneli tarafından puanlandı.

*Tablo 6: İki insan puanlayıcı arasındaki uyuşma (Krippendorff α).*

| Boyut | Ön deneme α (21 satır) | Asıl α (24 satır) |
|---|---|---|
| Doğruluk | 0,67 | 0,53 |
| Önem | 0,31 | 0,52 |
| Anlaşılırlık | −0,01 | 0,30 |
| En iyi | 0,76 | 0,43 (8 boşluk) |

Asıl puanlamada hiçbir boyut 0,67'ye ulaşmadı; insanlar arası uyuşma orta ila düşüktür. Bu yüzden sistem karşılaştırması kesin sıralama değil, yönlendirici bulgudur.

**Sistem karşılaştırması.** Yürütücünün puanları Tablo 7'de, ikinci puanlayıcının puanları Tablo 8'dedir.

*Tablo 7: Yürütücünün sistem puanları (36 satır, sistem başına 12 satır).*

| Sistem | Doğruluk | Önem | Anlaşılırlık | En iyi seçilme (12 boşluk) |
|---|---|---|---|---|
| S0 Taban | 3,83 | 3,25 | 3,67 | 3 |
| S1 Ara | 4,33 | 3,58 | 3,33 | 5 |
| S2 Güncel | 3,75 | 3,25 | 2,67 | 4 |

Beklenenin aksine en gelişmiş sistem (S2) yürütücünün puanlarında üstünlük göstermedi: S1 Doğruluk, Önem ve En iyi seçiminde önde, S2 Anlaşılırlıkta en düşüktür. Farklar çoğunlukla 0,5 puan civarındadır ve 12 boşluk ile düşük α'da anlamlı sayılamaz. Olası bir neden S2'nin daha uzun ve yoğun cümleler üretmesidir; bu neden sınanmamıştır.

P2'nin puanlarında iki aşamalı sistemler (S1 ve S2) üç boyutta da tek aşamalı S0'ın üzerindedir; S2'nin Anlaşılırlıkta en düşük olduğu bulgusu P2'de yinelenmez.

*Tablo 8: İkinci puanlayıcının (P2) sistem puanları (24 satır, sistem başına 8 Bavul boşluğu).*

| Sistem | Doğruluk | Önem | Anlaşılırlık | En iyi seçilme (8 boşluk) |
|---|---|---|---|---|
| S0 Taban | 3,50 | 3,25 | 3,50 | 2 |
| S1 Ara | 4,63 | 4,25 | 4,13 | 4 |
| S2 Güncel | 4,50 | 3,75 | 4,00 | 2 |

**Ortak puanlanan boşluklar (keşifsel).** İki kişinin de puanladığı 15 boşlukta (8 Bavul boşluğu ile 7 ön deneme boşluğu) iki puanın ortalaması alındığında Doğruluk S0'da 3,07, S1'de 4,40, S2'de 4,47'dir (eşleştirilmiş tam Wilcoxon: S0–S1 p=0,019; S0–S2 p=0,004). Önem 3,00 / 3,57 / 3,73'tür (S0–S1 p=0,27; S0–S2 p=0,022); Anlaşılırlıkta fark yoktur (p≥0,52). S1 ile S2 hiçbir boyutta ayrışmaz (p≥0,48). Bu, iki aşamalı hat lehine bir işarettir, kanıt değildir: 7 boşluk eski rubrikle puanlanmıştır; dokuz karşılaştırmalık Bonferroni düzeltmesinden sonra (eşik 0,0056) yalnız S0–S2 Doğruluk farkı anlamlı kalır; S0 ile S1 arasında yalnız aşama sayısı değil görsel model de değişir (Qwen3-VL-Plus yerine Gemini 3.1 Pro). Kaynak: `data/annotations/` altındaki S3 puan dosyaları.

**Otomatik metrikler** (76 boşluk veya 12 boşluk; ayrıntı ve dipnotlar `s3_insan_degerlendirme.md`):

*Tablo 9: S3 sistemlerinin otomatik ölçümleri.*

| Ölçüt | S0 | S1 | S2 |
|---|---|---|---|
| Yerleşen betimleme / 76 boşluk (Edge TTS) | 76 | 66 | 73 |
| Konuşmayla çakışma | 0 | 0 | 0 |
| Olay yakalama (3 klip ort.)† | 0,64 | 0,60 | 0,60 |
| Görsel kesinlik (Claude hakem)‡ | 0,79 | 0,81 | 0,71 |
| SRL F1 (12 boşluk, insan referansı) | 0,08 | 0,14 | 0,17 |
| BLEU-4 (12 boşluk) | 0,01 | 0,01 | 0,01 |
| chrF3 (12 boşluk) | 0,23 | 0,21 | 0,19 |
| BERTScore F1 (12 boşluk) | 0,59 | 0,61 | 0,60 |

† Referans olay listeleri (71 olay) insan onayından geçmemiş taslaktır; hakem tek koşu, farklar (≤0,04) gürültü düzeyindedir. ‡ Tek koşu; çelişen iddialar videoyla elle doğrulanmamıştır.

![Şekil 3: Üç sistemin (Taban, Ara, Güncel) yürütücü puanlı Doğruluk, Önem ve Anlaşılırlık ortalamaları (36 satır) ile yürütücü–ikinci puanlayıcı Krippendorff α değerleri (24 satır, eşik 0,67).](sekiller/s3_insan_puanlari.png)

Şekil 3, ara sistemin Doğruluk ve Önem'de önde olduğunu ve hiçbir boyutta α'nın 0,67 eşiğine ulaşmadığını gösterir. Kaynak: `data/annotations/s3_puanlama_faruk.xlsx`, `s3_puanlama_puanlayici2.xlsx`.

**LLM hakem bulgusu.** Gemini (video gören), Qwen-VL (kare gören) ve Claude 228 satırı puanladı; dördüncü hakem GLM-4.6V HTTP 429 nedeniyle hiç yanıt vermedi (olumsuz bulgu; denemeler iki kez yapıldı). Yürütücü–hakem α değerleri Doğruluk 0,10–0,42, Önem 0,27–0,42, Anlaşılırlık −0,50…0,15, En iyi ≤0'dır; hakemler Anlaşılırlığa 4–4,9 vererek ayırt etmez. Hiçbiri 0,67'ye yaklaşmadığından **LLM paneli sistem karşılaştırmasında kullanılmadı**; bu, LLM hakemin bu görevde güvenilir olmadığına dair olumsuz bir bulgudur. Gemini S2'nin yazarıdır (öz-tercih riski). Ön denemede Gemini–Faruk α Doğruluk'ta 0,62'ye çıkmıştı (7 çağrı, 21 satır): kare gören hakemler S2'yi sistematik düşük puanlarken video gören Gemini Doğruluk'ta öne çıktı; tam koşu için koşul "α≥0,67" sağlanmadı.

### 3.8. AS4: otomatik metrikler ve SRL metriği

*Tablo 10: Otomatik metriklerin yürütücü puanlarıyla Spearman korelasyonu (36 satır).*

| Metrik | Doğruluk ρ | Önem ρ | Anlaşılırlık ρ |
|---|---|---|---|
| SRL F1 | +0,19 | +0,33 (p=0,05) | +0,26 |
| BLEU-4 | +0,01 | +0,23 | +0,12 |
| chrF3 | +0,21 | **+0,54** (p<0,01) | **+0,60** (p<0,01) |
| BERTScore F1 | +0,08 | +0,37 (p=0,03) | +0,33 |
| Görsel kesinlik (n=35) | +0,04 | +0,21 | +0,19 |
| LLM hakem (3'lü ort., ilgili boyut) | **+0,47** | +0,42 | — |

Referans tabanlı metrikler Önem'i yakalarken Doğruluk'u yakalayamaz; tek insan referansı sahnedeki doğru ayrıntılardan yalnızca birini seçtiği için doğru ama referansta olmayan betimlemeler cezalandırılır. Görsel bilgi gören LLM hakemin sıralaması ise Doğruluk'la en yüksek ilişkiyi verir (kalibrasyonu düşük olsa da).

**Ön kayıtlı SRL V2 deneyi (başarısız deneme).** Karakter 3-gram yüklem eşlemesi eşanlamlı fiilleri kaçırdığı için (*uzanmak*–*yatmak*, *kaymak*–*kayıp gitmek*) gömme tabanlı V2 (`paraphrase-multilingual-MiniLM-L12-v2`, Reimers ve Gurevych, 2019) önceden kaydedilen kurallarla denendi. Taban benzerliği yalnız geliştirme kliplerinden hesaplandı (32 cümle, 22 fiil, 231 çift; b=0,5735). Sonuç: ana kümede V2, V0'ın gerisinde kaldı (Önem Δρ=−0,145, %95 GA [−0,483; +0,178]); bağımsız 21 satırda ek kazanç yoktu (Δρ=+0,004, [−0,181; +0,148]). Neden: bağlamsız Türkçe mastar fiillerde sahte yüksek benzerlik (*yatmak*–*kaymak* kosinüs 0,915, *yatmak*–*uzanmak* 0,893). **Karar: V2 reddedildi, V0 korundu.**

**Bağımsız teyit** (7 ön deneme boşluğu, 21 satır; eski rubrik): V0 Önem ρ=+0,71, Doğruluk+Önem +0,80; chrF3 sabit tutulunca kısmi ρ +0,50 ve +0,71 (anlamlı). Birleşik keşifsel 57 satırda chrF3 kontrol edilince BERTScore F1 ek bilgi taşımazken (+0,07, p=0,60) SRL V0 anlamlı kalır (+0,38, p=0,004). İki küme arasındaki yüksek varyans nedeniyle SRL F1, görsel kesinlik ve chrF3 ile birlikte tamamlayıcı yapısal metrik olarak kullanılır.

**SRL çıkarımının doğruluğu (#27, planlanandan sapma).** Plan, ~100 cümlenin elle SRL etiketlenmesiydi. Bunun yerine iki bağımsız LLM hakem (Claude Code ve Antigravity'deki Gemini tabanlı hakem) en çok 3 turda uzlaştı: 48 maddenin 47'sinde uzlaşı (37 tur 1, 9 tur 2, 1 tur 3), 1 uzlaşılamadı ve analiz dışı kaldı. LLM–LLM birebir uyuşma %83 (166 çerçeve çifti), uyuşan 20 çerçevenin 2'si yanlıştı (birlikte yanılma ≈%10). Kestirilen çerçeve doğruluğu DeepSeek %79, Claude %85. **Sınırlılık: insan doğrulaması yoktur**; sonuç "iki LLM'in uzlaşısı"dır. Karar #31: BERTurk SRL eğitimi açılmadı.

![Şekil 4: SRL çıkarımında iki LLM hakemin uzlaşısı (166 çerçeve çifti) ve DeepSeek ile Claude'un tahmini çerçeve doğrulukları.](sekiller/srl_metrik.png)

Şekil 4, LLM–LLM uyuşmasının %83, tahmini çerçeve doğruluğunun %79–85 olduğunu gösterir; insan doğrulaması yoktur. Kaynak: `data/annotations/srl_hakem/sonuc.json`.

**İkinci insan referansı ve insan–insan tavanı (#21).** İkinci puanlayıcı 19 boşluk için bağımsız referans yazdı (`teamul #15` için "1 sn'lik betimlenecek şey bulamadım" notuyla `(boş)`).

*Tablo 11: İnsan–insan tavanı: yürütücü ve P2 referanslarının birbirine karşı puanı.*

| Dilim | Boşluk | SRL V0 F1 | BLEU-4 | chrF3 | BERTScore F1 |
|---|---:|---:|---:|---:|---:|
| Ana küme | 12 | 0,353 | 0,056 | 0,404 | 0,675 |
| Ön deneme | 7 | 0,580 | 0,132 | 0,471 | 0,670 |
| Birleşik | 19 | 0,437 | 0,080 | 0,428 | 0,673 |

![Şekil 5: İnsan–insan tavanı (Faruk–P2) ile üç sistemin SRL F1, chrF3, BERTScore F1 ve BLEU-4 değerleri (19 boşluk).](sekiller/insan_tavani.png)

Şekil 5, sistemlerin insan tavanının altında kaldığını ve BLEU-4'ün insanlar arasında bile çok düşük olduğunu gösterir. Kaynak: `data/processed/s3_coklu_referans.json`.

İki insan arasındaki SRL F1 tavanı 0,35–0,58'dir; güncel sistemin (S2) SRL F1'i ana kümede 0,17 (tavan 0,35), ön denemede 0,35 (tavan 0,58), birleşik 19 boşlukta 0,24'tür (tavan 0,44); yani tavanın yaklaşık %48–61'i düzeyindedir. Referans olarak, puanları veren yürütücününki yerine P2'ninki kullanılınca SRL V0'ın Önem ilişkisi (ρ) ana kümede +0,33'ten +0,50'ye yükselir, ama ön denemede +0,71'den +0,38'e, birleşik kümede +0,53'ten +0,46'ya düşer; chrF3 üç kümede de düşer (birleşik kümede +0,56'dan +0,45'e). Yani SRL V0'ın öz-referans yanlılığına karşı sağlamlığı yalnız ana kümede görülmüştür, genel bir bulgu değildir. Çoklu-referans (`coklu_max`) ile tekil Faruk referansı arasındaki fark bootstrap GA'larında sıfırı keser. İkinci referans yalnızca S3 kümesi (12+7 boşluk) için vardır.

### 3.9. AS3 (M3): LLM ve damıtılmış TURNA karşılaştırması

Ayrıntı: `docs/rapor/as3_m3_deney.md`. **Düzen.** Üç test klibi, 76 dolu boşluk, 49'u taşan. Tüm modeller ve ayarlar deney öncesi donduruldu; dört yöntem aynı girdi ve hece bütçesiyle koştu (Edge TTS, kadın sesi, en çok 1,2×). Toplam 130 DeepSeek çağrısı. TURNA yerel, 0 çağrı.

*Tablo 12: Taşan boşluklarda (n=49) dört sığdırma yöntemi.*

| Ölçüt | `tts_only` (taban) | `llm_fit` | `llm_best_of_n` | `turna_m3` |
|---|---|---|---|---|
| Gerçek TTS 1,0× sığma | %20,4 | %77,6 | **%85,7** | %81,6 |
| Gerçek TTS 1,2× sığma | %53,1 | %93,9 | **%98,0** | %95,9 |
| Ort. hece | 34,3 | 22,9 | 21,3 | 20,8 |
| BERTScore P / R / F1 | 1 / 1 / 1 | 0,883 / **0,781** / **0,828** | 0,878 / 0,751 / 0,808 | **0,913** / 0,757 / 0,826 |
| Kip kayması | %0 | %2,0 | %2,0 | **%0** |
| GPT-2 NLL | 4,98 | 5,63 | 5,82 | **5,56** |
| API çağrısı | 0 | 81 | 49 | **0** |

`turna_m3`, `tts_only` tabanını tüm sığma ölçütlerinde anlamlı biçimde geçer (1,0×: p=1,9×10⁻⁹; 1,2×: p=9,5×10⁻⁷; McNemar). LLM tabanlarıyla sığma oranları arasında bu örneklemde anlamlı fark saptanmadı (McNemar p≥0,727; bu bir denklik testi değildir); fark, BERTScore P'de (turna lehine +0,030/+0,036, p=0,0004) ve GPT-2 NLL'de (llm_best_of_n'ye göre −0,268, p=0,032) vardır. Bu, **sıfır API çağrısıyla LLM tabanlarına yakın sığma** anlamına gelir; "daha iyi" anlamına gelmez, çünkü anlam korunumu (BERTScore R) llm_fit'in gerisindedir (−0,025, p=0,031) ve kısa boşluklarda (<3 sn, n=13) 1,2× sığma %84,6 ile llm_fit'in %100'ünün altındadır. Kör insan akıcılık puanlaması için 60 satırlık çalışma kitabı hazırlandı ama doldurulmadı (bölüm 4.3).

![Şekil 6: Taşan 49 boşlukta dört yöntemin TTS sığma oranı, anlam korunumu ve dilbilimsel strateji kullanım oranları (tts_only, llm_fit, best-of-N, TURNA).](sekiller/m3_sikistirma.png)

Şekil 6, damıtılmış TURNA'nın LLM tabanlarıyla benzer sığmaya API'siz ulaştığını ve strateji olarak ekle yoğunlaştırma ile zarf-fiil yerine kesmeye dayandığını (bölüm 3.10) gösterir. Kaynak: `data/processed/as3_test_results.json`, `m3_strateji_ozet.json`.

**Geliştirme (dev) sonuçları (TURNA doğrulaması, n=94 çift):** hece sığma %85,1, hece hedefini tutma %74,5, hece MAE 1,29, kip kayması %0; BERTScore F1 kaynağa göre 0,808, DeepSeek çıktısına göre 0,879. Dev taşan boşluklarda (n=7): `tts_only` 1,0× %14,3 / 1,2× %28,6; `llm_fit` %42,9 / %85,7; `llm_best_of_n` %71,4 / %85,7; `turna_m3` %85,7 / %100.

### 3.10. M3 sıkıştırma stratejilerinin dilbilimsel analizi (#47)

Ayrıntı: `docs/rapor/m3_sikistirma_stratejileri.md`. 49 taşan boşluk × 3 yöntem = 147 çıktı, altı strateji ve bir anlam-kayması bayrağıyla etiketlendi: kural/biçimbilim dedektörü (`compress_ops.py`) + bir LLM dilbilgisi hakemi; 17 çapraz uyarı tek tek incelendi, etiket hatası bulunmadı. İki katmanın da aynı model ailesine dayanması nedeniyle etiketler insanca doğrulanmamıştır (sınırlılık).

*Tablo 13: Taşan 49 boşlukta sıkıştırma stratejileri ve anlam korunumu.*

| Strateji / ölçüt | `llm_fit` | `llm_best_of_n` | `turna_m3` |
|---|---|---|---|
| Ekle yoğunlaştırma | %57,1 | %42,9 | %8,2 |
| Zarf-fiil birleştirme / kısaltma | %24,5 | %20,4 | %4,1 |
| Tam özne düşürme | %2,0 | %2,0 | %2,0 |
| Özne niteleyici kısaltma | %26,5 | %24,5 | %32,7 |
| Cümle/olay atma | %36,7 | %55,1 | %49,0 |
| Yeni sözcük oranı | 0,095 | 0,076 | 0,019 |
| Tam anlam korunumu | %63,3 | %40,8 | %28,6 |
| Ağır anlam hatası | %6,1 | %0,0 | %14,3 |

Bulgu: Büyük LLM'ler Türkçeye özgü eklemeli yoğunlaştırma ve zarf-fiil stratejilerini kullanırken damıtılmış TURNA neredeyse saf ekstraktif kesmeye dayanır (yeni sözcük oranı llm_fit'e göre −0,076, p=0,0004). Bu, TURNA'nın yüksek BERTScore P / düşük R profilini açıklar. Tam özne düşürme her yöntemde nadirdir (1/49); modeller özne yerine niteleyiciyi kısaltmayı seçer, bu da "kim yapıyor" bilgisinin korunduğunu gösterir. **Otomatik metrik körlüğü:** ağır anlam hatalı çıktılarda (n=10) BERTScore F1 (0,817) ve GPT-2 NLL (5,56) hafif eksik çıktılardan (0,796; 5,67) daha iyidir; yani bu iki metrik tek başına olgusal hatayı yakalamaz.

### 3.11. M1 ve M2 uygulaması; AS1 ve AS2

**M1 yüz kümeleme ve ad eşleme (#33).** InsightFace (GPU, 2 kare/sn) ile 6 klipte yüz kümeleri çıkarıldı. Adlı yüz tespiti (kadro fotoğrafıyla eşleşen/toplam): `cd` 330/381, `sivas_900` 139/236, `teamul` 102/274, `sivas_3000` 52/318; `yerdekiler` ve `bavul` 0 (kadro fotoğrafı yok). Eşikler elle belirlenmiştir; altın etiketlerle yapılan tarama kazanç getirmemiştir (aşağıda, AS1).

**Diyalogdan adlandırma (#34).** Kural tabanlı; 15 birim test. Üç geliştirme klibi için `dialogue_names.json` üretildi.

**Görsel işaretleme (#35).** `cd` klibinde üç boşlukta Qwen: işaretli karede doğru karakter adı 3/3, işaretsiz 0/3; yanlış ad 0. 12 Qwen çağrısı. Çok küçük örnek (3 boşluk, tek klip), kanıt değil işaret düzeyindedir. İşaretleme iki aşamalı ana hatta başlangıçta bağlanmamıştı; M2'de (`--mark-faces`) bağlandı.

**Aktif konuşmacı ve adlı altyazı (#36).** Adlı konuşmacı oranları: `sivas_900` 4/4, `cd` 3/4, `teamul` 2/3, `yerdekiler` 1/2, `sivas_3000` 0/1, `bavul` 0/3. `cd` içinde SPEAKER_03'te Emre/Duygu çakışması vardır; `sivas_900`'de bir ad iki konuşmacıya düşebilmiştir.

**M2 (#42).** `cd` klibinde 3 boşlukta üç varyant (a: yok, b: yakın, c: adlı+geniş) karşılaştırıldı: sızan K-kodu sayısı a/b varyantlarında 2, c'de 0; adlı betimleme 0 → 2. Örnek çok küçüktür (tek klip, 3 boşluk). Yazar model (qwen-plus) betimleme metnine `K1`/`K5` kimliklerini sızdırıyordu; kusur sonradan giderildi: yazar çıktısında `K<sayı>` kodu görülürse yazara bir kez yeniden yazdırılır, yine kalırsa kişi tanımıyla deterministik değiştirme yapılır (`tests/test_kcode.py`). `cd` a/b koşularında 4 sızıntının 4'ü yeniden yazımla düzeldi. Yan etki: yeniden yazım içeriği değiştirebilir (b #0 "su döküyor" → "yemeğe bakıyor").

![Şekil 7: Klip başına yüz tespiti sayısı ve kadro eşlemesiyle adı bulunan tespit oranı.](sekiller/yuz_kumeleme.png)

Şekil 7, kadro fotoğrafı bulunan klipler (cd, sivas) ile bulunmayanlar (yerdekiler, bavul) arasındaki adlandırma farkını gösterir. Kaynak: `data/interim/*.faces.json`.

![Şekil 8: `cd` klibinde aynı karenin işaretsiz ve yüz kutusu ile ad işaretli hali ve iki koşulun ürettiği betimleme.](sekiller/m1_isaretli_kare.png)

Şekil 8, yüz işaretlemenin doğru karakter adını betimlemeye taşıdığı örneği gösterir (kare düşük çözünürlüklüdür). Kaynak: `data/interim/m1_marking/cd_8qpR3Xbqq6A_1416.{plain,marked}.json`.

**AS1 (#37): karakter adlandırma kaynağı.** Ayrıntı: `docs/rapor/as1_karakter.md`, sayılar `data/processed/as1_results.json`. Koşullar: (a) yalnız diyalog (M1 kural tabanlı adlandırma), (b) yalnız kadro fotoğrafı (yüz kümesi + tek yüz aktif konuşmacı), (c) birleşim. Her altın konuşma segmenti, en çok zaman örtüşen sistem segmentiyle eşlenir; kapsam = ad verilen/tüm, kesinlik = doğru/verilen, duyarlılık = doğru/tüm. "Altın girdi" koşulunda sistem transkripti ve diarizasyonu yerine altın metin ve segment sınırları verilir (kusursuz diarizasyon, ad yok). MATCH_SIM/MATCH_MARGIN eşikleri yalnız geliştirme kliplerinde tarandı; 0,40–0,55 aralığında sonuç düz çıktı (seçilen 0,55/0,10, test sonuçları varsayılanla birebir aynı), yani eşik ayarı bir kazanım getirmedi.

*Tablo 14: AS1 ana sonucu: konuşmacı adlandırma, yalnız insan etiketleri (`sivas_900`, `sivas_3000` ve `bavul`; 67 segment).*

| Koşul | Kapsam | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|---|
| (a) diyalog | 0,43 | 0,24 | 0,10 | 0,15 |
| (b) kadro fotoğrafı | 0,48 | 0,31 | 0,15 | 0,20 |
| (c) birleşim | 0,79 | 0,19 | 0,15 | 0,17 |
| altın girdi, (a) | 0,24 | 0,69 | 0,16 | 0,27 |
| altın girdi, (c) | 0,57 | 0,29 | 0,16 | 0,21 |

Boşlukta görünen karakter (insan, 64 altın ad): (b) kesinlik 1,00, duyarlılık 0,17, F1 0,29 (yalnız fotoğraflı karakterlerde 0,51); (c) 1,00 / 0,19 / 0,32 (fotoğraflı 0,55). *Gümüş etiketlere karşı (yalnız bilgi amaçlı, 90 segment, 4 klip):* (a) F1 0,45, (b) 0,65, (c) 0,66; altın girdili (c) 0,82. Gümüş değerler insan değerlerinden belirgin iyimserdir; ancak insan kümesi tek klibe (sivas_900, 53 segment) dayandığından fark etiket kalitesinden ayrıştırılamaz ve gümüş etiketler Gemini kaynaklıdır.

Bulgular: (1) Birleşim kapsamı artırır (0,48 → 0,79) ancak insan alt kümesinde kesinliği düşürür (0,31 → 0,19); yanlış kimlik fazladan kimlikten kötü olduğundan (c) bu kümede varsayılan olarak savunulamaz. (2) Altın transkript ve diarizasyon, diyalog adlandırmasında kesinliği 0,24'ten 0,69'a çıkarır (kapsam düşer); yani ASR ve konuşmacı ayrımı hataları yanlış ad üretir. Ancak altın girdiyle bile 67 segmentin yalnız 11'i doğru adlandırılır (duyarlılık (a)'da 0,10'dan 0,16'ya, (c)'de 0,15'ten 0,16'ya çıkar). Asıl sınır bu nedenle adlandırmanın kendisidir; olası nedenler diyalogda adın az geçmesi, kadro fotoğrafı eksikliği ve aktif konuşmacı sezgisinin hatalarıdır. (3) Yüz kesinliği yüksek, duyarlılık düşüktür: karakterlerin çoğunun fotoğrafı yoktur. Test insan alt kümesi (14 segment) yalnızca betimleyicidir: (a), (b), (c) hiç doğru ad üretmemiştir.

*Hata örnekleri ((c)):* `sivas_900` 10,0 sn "Ne oldu lan?": altın Öğretmen, sistem Aslan (ekrandaki tek yüz dinleyen Aslan olduğundan aktif konuşmacı sezgisi öğretmenin konuşmacı kimliğini Aslan kümesine bağlar; öğretmenin 22 segmenti Aslan diye adlandırıldı). `sivas_3000` 131,9 sn: altın Baba, sistem Şahin (Baba'nın fotoğrafı yok; neden ayrıca doğrulanmadı). `cd` 26,7 sn: altın Duygu, sistem Emre (çok kişili sahnede çakışan repliklerde diarizasyon karışmış olabilir; doğrulanmadı).

**AS2 (#43) ve modül çıkarma ablasyonu (#45).** Aynı 6 klip ve 137 boşlukta, aynı model ve bayraklarla yalnız koşul değiştirilerek beş koşul karşılaştırıldı (tek koşu): `tam` (M1 yüz/kadro adları ve işaretli kareler, M2 yakın diyalog bağlamı, DeepSeek ile M3 hece sığdırma), `m2siz` (diyalog bağlamı yok), `genis` (geniş diyalog bağlamı), `m1siz` (karakter adı ve işaret yok), `m3suz` (sığdırma ve ekran yazısı ekleme öncesi yazar metni, `betimleme_ham`; ayrı koşu değildir). Koşulların tümü Aşama 1'de video günlüğü değil kare dizisi kullanır, çünkü yüz işaretleme (`--mark-faces`) yalnız karelerle çalışır; bu yönüyle 3.6'daki son hattan ayrılırlar. Sonuçlar `data/processed/eval_systems.json` (`abl:*`, `eslesmis_tam_vs`) ve `docs/rapor/s5_karsilastirma.md` içindedir. Tablo insan alt kümesindedir (43 dolu, 13 boş boşluk); son sütun chrF farkıdır (koşul − `tam`, eşleştirilmiş Wilcoxon).

*Tablo 15: Ablasyon sonuçları (insan alt kümesi: 43 dolu, 13 boş boşluk).*

| Koşul | Doldurma | Doğru susma | Hece sığma | chrF | BERTScore F1 | SRL F1 | chrF farkı (koşul − tam), Wilcoxon p |
|---|---|---|---|---|---|---|---|
| tam | 0,930 | 0,538 | 0,978 | 0,226 | 0,562 | 0,106 | — |
| m2siz | 0,907 | 0,462 | 0,957 | 0,261 | 0,561 | 0,163 | +0,035, p=0,029 |
| genis | 0,930 | 0,538 | 0,978 | 0,245 | 0,564 | 0,170 | +0,018, p=0,66 |
| m1siz | 0,907 | 0,538 | 0,978 | 0,276 | 0,573 | 0,205 | +0,050, p=0,054 |
| m3suz | 0,907 | 0,538 | —* | 0,222 | 0,556 | 0,106 | −0,004, p=0,18 |

*`m3suz` hece sığması gösterilmedi: ham metin üzerinde ölçülen oran 1,000'dir (n=45), ancak `tam` için n=46'dır; ham metni boş kalan bir boşluk dışarıda kaldığından iki oran aynı boşluk kümesinde ölçülmemiştir ve doğrudan karşılaştırılamaz.

BERTScore farklarının hiçbiri anlamlı değildir (p≥0,10); doldurma farkları McNemar p=1,0'dır. Tüm boşluklarda (insan ve gümüş, n=112) hiçbir chrF veya BERTScore farkı anlamlı değildir (p≥0,17).

Yorum: Hipotezler desteklenmedi. İnsan alt kümesinde M1 ve M2'yi kaldırmak referans örtüşmesini düşürmedi; tersine chrF ve SRL F1 arttı (`m2siz` için anlamlı, `m1siz` için sınırda). Tüm boşluklarda fark yoktur. Olası açıklamalar şunlardır (hiçbiri ayrıca sınanmadı). (1) AS1 bulgusuna göre birleşik adlandırma `sivas_900`'de öğretmeni "Aslan" diye adlandırır; `tam` koşulu bu yanlış adları betimlemeye taşıyor olabilir ve insan alt kümesi büyük ölçüde `sivas_900` ve `bavul` boşluklarından gelir. (2) İnsan referansları çoğunlukla "adam", "çocuk" gibi genel ifadeler kullanır; ad kullanan betimleme sözcük örtüşmesinde ceza alabilir ve chrF ile SRL F1 ad doğruluğunu ödüllendirmez. (3) Tek koşu, n=43 ve çoklu karşılaştırma düzeltmesi yoktur; `m2siz` için p=0,029, Bonferroni düzeltmesiyle (4 karşılaştırma, eşik 0,0125) anlamlı değildir. M3'ün etkisi bu ablasyonla ölçülememiştir: `tam` koşusunda yazar metinlerinin hiçbiri hece hedefini aşmadığından sığdırma hiç devreye girmemiştir (DeepSeek çağrısı 0). `m3suz` ile `tam` arasındaki fark, 6 metne kodla eklenen ekran yazılarından gelir. M3'ün kanıtı AS3 deneyidir (bölüm 3.9). Maliyet: 24 koşu yaklaşık 9,9 $ Vertex kredisi (tahmini; fatura görülmedi).

![Şekil 9: AS1 karakter adlandırma F1 ve ablasyon koşullarında chrF/SRL F1 (insan alt kümesi).](sekiller/as1_as2_sonuc.png)

Şekil 9, sol panelde AS1 karakter adlandırma ölçülerini, sağ panelde ablasyon koşullarının insan alt kümesindeki chrF ve SRL F1 değerlerini gösterir (tablolar bu bölümdedir).

**ASR, konuşmacı ayrımı ve ses olayı ölçümü (#18, #16).** Ayrıntı: `docs/rapor/s5_asr_ses.md`, ham sonuç `data/processed/asr_sounds_eval.json`; API çağrısı yok, tek koşu. İnsan altın alt kümesi küçüktür (66 segment, 192 kelime; çoğu `sivas_900`), gümüş altın Gemini kaynaklıdır; güven aralığı verilmemiştir, sayılar yön göstericidir.

*Tablo 16: WhisperX hata oranları.*

| Altın kaynağı | Segment | Kelime | WER | CER |
|---|---|---|---|---|
| İnsan (ana sonuç) | 66 | 192 | 0,141 | 0,075 |
| Gümüş | 90 | 368 | 0,185 | 0,076 |
| Tümü | 156 | 560 | 0,170 | 0,076 |

WhisperX segment düzeyinde, altın segment kimliğiyle eşlenerek ölçüldü. 164 segmentten 4 Whisper halüsinasyonu ve altın metni yalnız `[Kürtçe]` etiketinden oluşan 4 `bavul` segmenti (Türkçe kelime içermez) çıkarıldı; 156 segment kaldı. Ses olaylarında 35 altın olayın 12'si (dev 7, test 5) AST etiket kümesinde karşılığı olmayan `diger:*` sınıfındadır ve puanlanmadı; 23 olay puanlandı (dev 12, test 11). Klip bazında WER 0,11–0,32 aralığındadır (`sivas_900` insan 0,137, `bavul` insan 0,177, `teamul` gümüş 0,323). Whisper halüsinasyonu yalnız `yerdekiler`'de görüldü (4/6 segment); diğer beş klipte yoktur. Konuşmacı ayrımı (süre ağırlıklı Macar eşlemesiyle segment doğruluğu; tam DER değildir): `sivas_900` 0,906, `bavul` 0,900, `cd` 0,791, `teamul` 0,483, `sivas_3000` 0,304; `sivas_3000`'de altın 7 konuşmacıya karşın sistem tek konuşmacı buldu (kümeleme çökmesi). Bu, AS1'de altın girdinin yanlış adları azaltmasıyla tutarlıdır. Ses olayı (AST; IoU ≥ 0,3 veya merkez içeride; AST beyaz listesi dışı 5 olay hariç): geliştirme kliplerinde (12 olay) eşik taraması ayırt edici değildir (F1 0,095 → 0,100, fark bir olay); mevcut eşikler korundu. Test klipleri (11 puanlanan olay): kesinlik 0,176, duyarlılık 0,273, F1 0,214 (yalnız insan etiketli 3 olayda F1 0,200). Kapı F1 0,67, köpek havlaması 1,0; müzik 12 yanlış pozitif üretti, konuşma içi bağırma 4 kez kaçırıldı. Hata örnekleri: `teamul` seg. 2 altın "Eskiler alıyorum, hurdalar alıyorum!" / sistem "Emin oluyor, eski alıyor, onur alıyor!" (sokak satıcısı bağırması ve gürültü); `sivas_900` seg. 52 altın "Hindistan cevizleri nerede kardeş?" / sistem "İnsan gözlerini arttır." Sınırlılık: ses kümesi çok küçüktür, AST skorları kaydedilmediğinden eşik yalnız yükseltme yönünde tarandı.

### 3.12. Uçtan uca çok kipli LLM karşılaştırması (#46)

**Soru.** Video+ses alan genel amaçlı bir çok kipli model, tüm modüler hattın yaptığını tek çağrıda yapabilir mi? Araştırma notu: `docs/arastirma/2026-12-20-uctan-uca-cok-kipli.md`.

**Düzen.** 4 model × 6 klip × 2 koşul = 48 çıktı: Gemini 3.1 Pro ve Gemini 3.8 Flash (Vertex), `qwen3.5-omni-plus` ve `qwen3-omni-flash` (DashScope; Qwen3-Omni: Xu vd., 2025). Koşullar: (a) `serbest`: yalnız video+ses; (b) `bosluklu`: video+ses + sistemin boşluk listesi ve hece sınırları. Maliyet üst sınırı 15 $ olarak onaylandı; gerçekleşen toplam **2,51 $** (Gemini 1,20 $; Qwen 1,31 $). `qwen3-omni-flash` 150 sn'lik süre sınırı nedeniyle 180 sn'lik klipler 2×90 sn parçaya bölündü ve önceki parçanın betimlemeleri bağlam olarak verildi; `cd` (90 sn) bölünmedi. Qwen modellerine videolar 10 MB base64 sınırı nedeniyle 360p/10 fps'e düşürülerek verildi, Gemini orijinal videoyu aldı (adil olmayan bir koşul farkı; bölüm 4.3). Türkçe desteği Qwen-Omni sayfalarında adıyla doğrulanmamıştı; pilot koşuyla sınanmıştır.

*Tablo 17: Boşluklu koşulda uçtan uca modeller (137 boşluk; hece sığma yalnız üretilen çıktılar üzerinden).*

| Model | Üretilen / 137 boşluk | Sığan | Hece sığma (üretilen içinde) | Maliyet ($) |
|---|---:|---:|---:|---:|
| Gemini 3.1 Pro | 120 | 120 | 1,00 | 0,958 |
| Gemini 3.8 Flash | 76 | 70 | 0,92 | 0,242 |
| qwen3.5-omni-plus | 137 | 101 | 0,74 | 0,869 |
| qwen3-omni-flash | 137 | 75 | 0,55 | 0,444 |

Gemini modelleri bazı boşlukları boş bırakır: doldurulan boşluk oranı Pro 120/137 (%88), Flash 76/137 (%55), iki Qwen modeli 137/137. Üretilen boşluklarda tam sığma, boş bırakma tercihiyle birlikte okunmalıdır; boş bırakılan boşluk "doğru karar" mı "kaçırma" mı, referans AD olmadan söylenemez. Her iki Qwen modeli `cd` klibinde 3 boşluğun hiçbirinde sığma sağlayamadı. `qwen3-omni-flash`, serbest koşulda 164 çıktı üretti (cd klibinde 52) ve bir çıktısı bozuk/boştu; Pro 56, Flash 46, plus 57 çıktı üretti. Serbest koşulda çıktının bir boşlukla ilişkisi olmadığından sığma hesaplanmaz; bunun yerine betimleme süresinin diyalogla çakışması (örnek: Pro `sivas_900` için 23,03 sn, oran 0,224; Flash `teamul` 2,98 sn) ölçüldü. Çakışma oranı = çakışan süre / betimleme süresidir. Altı klip toplamında oran Gemini 3.8 Flash %6, Gemini 3.1 Pro %9, qwen3.5-omni-plus %14, qwen3-omni-flash %21'dir (`ozet.json`). Çakışma, uçtan uca modellerin boşluk bilgisi olmadan sessiz bölgeyi seçemediğini gösterir; modüler hatta çakışma 0'dır.

![Şekil 10: Modüler hat (güncel `tam` koşusu ve eski çıktı) ile dört uçtan uca çok kipli modelin insan alt kümesinde davranış (doldurma, doğru susma, hece sığma) ve referansla örtüşme (chrF, BERTScore, SRL F1) ölçüleri. Eski modüler çıktı `cd` klibini içermez (134 boşluk).](sekiller/sistem_karsilastirma.png)

Şekil 10, güncel modüler hattın (`tam`) doldurma, susma ve sığmayı birlikte dengelediğini gösterir: doğru susma 0,54 (eski çıktıda 0,15), sığma 0,98, chrF 0,23. Gemini modelleri daha seçicidir (doğru susma 0,69–0,77); Flash bunu dolu boşlukların yarısına yakınını boş bırakarak yapar. Qwen modelleri hiç susmaz ve hece sınırını daha sık aşar. Tek koşu; farklar için güven aralığı yoktur. Kaynak: `data/processed/eval_systems.json`, betik `scripts/figures/sistem_karsilastirma.py`.


**Modüler hatla kıyas ve referans metrikleri.** Ayrıntı: `docs/rapor/s5_karsilastirma.md`, ham sonuç `data/processed/eval_systems.json`. Altı klip, 137 boşluk; metrikler referansı dolu boşluklarda hesaplanır (sistem boşsa 0), "doldurma" ve "doğru susma" sırasıyla referansı dolu ve `(boş)` boşluklarda orandır. **Ana sonuç insan alt kümesidir** (56 boşluk: 43 dolu, 13 boş):

*Tablo 18: Modüler hat ve uçtan uca modeller (insan alt kümesi: 43 dolu, 13 boş boşluk).*

| Sistem | Doldurma | Doğru susma | Hece sığma | chrF | BERTScore F1 | BLEU-4 | SRL F1 |
|---|---|---|---|---|---|---|---|
| Gemini 3.1 Pro | 0,907 | 0,692 | 1,000 | 0,188 | 0,541 | 0,042 | 0,120 |
| Gemini 3.8 Flash | 0,581 | 0,769 | 1,000 | 0,138 | 0,342 | 0,026 | 0,105 |
| qwen3.5-omni-plus | 1,000 | 0,000 | 0,875 | 0,207 | 0,607 | 0,039 | 0,100 |
| qwen3-omni-flash | 1,000 | 0,000 | 0,804 | 0,206 | 0,563 | 0,029 | 0,056 |
| Modüler hat (eski çıktı) | 1,000 | 0,154 | 1,000 | 0,223 | 0,619 | 0,062 | 0,124 |
| Modüler hat (güncel, `tam`) | 0,930 | 0,538 | 0,978 | 0,226 | 0,562 | 0,042 | 0,106 |

Modüler hattın "eski çıktı" satırı, ablasyon koşularından önce geliştirme sürecinde video günlüğüyle üretilmiş son çıktıdır (`fit.2v5-gemini-3.1-pro-preview.deepseek-chat.json`); `cd` klibinde bu dosya olmadığından 134 boşluk üzerinden hesaplandı. Güncel hat `tam` koşusudur (M1+M2+M3, 6 klip, 137 boşluk) ve Aşama 1'de yüz işaretli kare dizisi kullanır (bölüm 3.11). İki satır arasında hem modüller hem Aşama 1 girdisi değiştiğinden aradaki fark modüllerin etkisi olarak okunamaz.

Bulgular: (1) Güncel hat uçtan uca modellere göre yalnız chrF'de birincidir (0,226). BERTScore'da qwen3.5-omni-plus (0,607), SRL F1'de Gemini 3.1 Pro (0,120) daha yüksektir; hece sığmada iki Gemini modeli (1,000) öndedir. Eski çıktı dört örtüşme metriğinde de uçtan uca modellerin biraz üzerindedir, ama doğru susması zayıftır (0,15). Farklar küçüktür, her sistem tek koşudur ve güven aralığı verilmemiştir; bu deneyde sistemler ayırt edilememiştir. (2) Her iki Qwen modeli her boşluğu doldurur (doğru susma 0,00) ve hece sınırını aşar (sığma 0,80–0,88). (3) Gemini 3.1 Pro, referansı boş boşluklarda kısmen susmayı bilir (0,69; n=13, çok küçük örnek); güncel hat 0,54'tedir. Bu 13 boşluğun 12'si geliştirme klibi `sivas_900`'dendir (bölüm 4.3). Gereksiz betimleme sorunu (bölüm 3.13 f) böylece ölçülmüş oldu. (4) Tüm sistemlerde chrF 0,14–0,23 ve SRL F1 0,06–0,12'dir; bu, iki insan arasındaki tavanın (SRL F1 0,44) altındadır.

*Gümüş alt küme* (81 boşluk; **Gemini 3.1 Pro ile üretilmiş referanslar, Gemini tabanlı sistemler kayrılır, yalnız bilgi amaçlı**): Gemini 3.1 Pro chrF 0,275, BERTScore 0,620, SRL F1 0,237; modüler hat 0,173 / 0,542 / 0,109. Gümüşte sıralamanın insan alt kümesinden farklı çıkması öz-referans etkisiyle tutarlıdır ama ayrıştırılamaz.

*Serbest koşul çakışması:* çakışma oranı Gemini 3.8 Flash 0,063, Gemini 3.1 Pro 0,089, qwen3.5-omni-plus 0,136, qwen3-omni-flash 0,208 (çakışan süre / toplam betimleme süresi).

### 3.13. Belirgin hata örnekleri

Bu bölümdeki örnekler kaynak dosyalardaki çıktılardan olduğu gibi alınmıştır.

**(a) Sıkıştırmada anlamsal kaynaşma — metrik yanılması** (`bavul #00`, boşluk 6,33 sn, 30 hece):
- Kaynak: "İki ayak, çizgili çorap ve siyah beyaz terlikle ıslak zeminin üzerine yanaşır. Zeminde su lekeleri ve yeşil bir sulama borusu uzanır."
- `turna_m3`: "İki ayak, çizgili çorap ve siyah beyaz terlikle ıslak zeminin üzerine uzanır."
- Hata: İlk cümlenin öznesi ikinci cümlenin yüklemiyle birleşmiş ve sahne bozulmuştur; BERTScore F1 yine de 0,856'dır.

**(b) Renk halüsinasyonu** (`bavul #07`): "kırmızı kıyafeti indirip" → TURNA "siyah kıyafeti indirip yerine siyah asmaya başlar"; ayrıca 33/30 hece. BERTScore F1 0,905.

**(c) Nesnenin dolaylı tümlece kayması** (`teamul #07`, 2,18 sn): "yeşil arabayı iterek yavaşça yolun ortasına giriyor" → "Bisikletli kişi arabaya giriyor."

**(d) Aşırı kısaltma** (`bavul #14`): 30 hece bütçesinde 13 hecelik çıktı; ikinci eylem ("sepeti kaldırıp koşarak dışarı çıkar") silindi.

**(e) Çok dar boşluk** (`bavul #20`, 1,87 sn, 11 hece): TURNA çıktısı 16 hece, 1,2×'te bile taşar ve "iki kişi" öznesini düşürür.

**(f) Betimleme gereksiz** (`teamul #15` ve `#24`): Görsel olarak betimlenecek eylem yoktur; ikinci puanlayıcı da `#15` için "betimlenecek şey bulamadım" yazmıştır. Boşluk tespitçisi ≥1 sn her sessizliğe aday açtığı için sistem gereksiz cümle üretir. Önem kapısı eklenmedi.

**(g) K-kodu sızıntısı** (M2): yazar modelin metne `K1`, `K5` kimlikleri yazması; M2 adlı konfigürasyonda 0'a indi ama diğerinde 2 kez görüldü.

**(h) Konuşmacı adı çakışması**: `cd` SPEAKER_03 için Emre/Duygu çakışması; `sivas_900`'de bir ad iki konuşmacıya düştü.

**(i) Whisper uydurması**: KAPI 1 transkriptinde "abone ol", "Altyazı M.K." satırları (4 altyazı kartı).

**(j) SRL yüklem eşleme hatası**: *Ayşe*–*çocuk*, *uzanmak*–*yatmak* eşleşmedi; `sivas_3000`'de üç sistemin SRL F1'i 0,00'dır.

*Tablo 19: (a)–(d) örneklerinin özeti; yüksek BERTScore ağır anlam hatalarını yakalamaz (kaynak: `as3_m3_deney.md` bölüm 4).*

| Örnek | Kaynak betimleme (özet) | `turna_m3` çıktısı | Hata türü | BERTScore F1 |
|---|---|---|---|---|
| `bavul #00` | "İki ayak, çizgili çorap ve ... ıslak zeminin üzerine yanaşır. Zeminde su lekeleri ve ... boru uzanır." | "... ıslak zeminin üzerine uzanır." | Özne–yüklem kaynaşması | 0,856 |
| `bavul #07` | "... kırmızı kıyafeti indirip yerine siyah birini asmaya başlar." | "... siyah kıyafeti indirip yerine siyah asmaya başlar." (33/30 hece) | Renk halüsinasyonu, hece aşımı | 0,905 |
| `teamul #07` | "... yeşil arabayı iterek yavaşça yolun ortasına giriyor." | "Bisikletli kişi arabaya giriyor." | Nesne→dolaylı tümleç kayması | 0,740 |
| `bavul #14` | "... çantayı düzeltir. Sonra sepeti kaldırıp koşarak dışarı çıkar." | "Başörtülü kadın çantayı düzeltiyor." | Aşırı kısaltma, eylem kaybı | 0,735 |

### 3.14. Planlanan çalışma ile gerçekleşen çalışma

*Tablo 20: Planlanan ve gerçekleşen çalışma.*

| Planlanan | Gerçekleşen | Neden / not |
|---|---|---|
| Hedef 40–50 AD boşluğu, 2–3 yapım | 6 klip, 5 yapım, toplam 137 boşluk (test 76) | Klip sayısı artırıldı; ana veri tek yapımda (Sivas) yoğun |
| Whisper çıktısını elle düzelt (#18), referans AD (#19, #20) | Hibrit: 2 klip (sivas_900, bavul) tamamen insan, diğer 4 klipte boş hücreler Gemini 3.1 Pro ile "gümüş" dolduruldu (insan: transkript 70, betimleme 56, boşluk karakteri 47, ses olayı 13 kayıt; gümüş: 94 / 81 / 90 / 22) | Zaman yetmedi; gümüş etiketler insan doğrulamasından geçmedi ve Gemini tabanlı sistemleri kayırabilir, ana sonuçlar insan alt kümesindedir |
| Tüm 228 satırı yürütücü puanlar | 36 satır (12 boşluk); Teamül puansız | Zaman kısıtı; kalan yalnız LLM paneli |
| İkinci puanlayıcı 20+25 boşluk | 24 satır (8 Bavul boşluğu) + 21 ön deneme | α<0,67 |
| ~100 cümle elle SRL etiketi (#27) | İki LLM hakem, 48 madde (47 uzlaşı) | İnsan doğrulaması yok |
| LLM paneli: 4 hakem | 3 hakem; GLM 429 | Servis yoğunluğu |
| BERTurk SRL eğitimi (koşullu) | Açılmadı | LLM-SRL %79–85 yeterli bulundu |
| SRL V2 (gömme) | Ön kayıtlı deney reddedildi | Sahte yüksek benzerlik |
| M1 görsel işaretleme ana hatta | Önce bağlanmadı; M2'de `--mark-faces` ile bağlandı | Plan sırası |
| Kare tabanlı Aşama 1 | S2 sisteminde video günlüğü; `tam` koşusunda (ablasyon ve kıyas) yine kare tabanlı | Video günlüğü kritik olayları daha iyi yakaladı; yüz işaretleme ise yalnız karelerle çalışır |
| Yazar DeepSeek | Gemini 3.1 Pro | Kontrol listesi 6+4 / 4+3; ancak uydurma |
| Kör insan akıcılık puanlaması (AS3) | Şablon hazır, puanlanmadı | Zaman |
| Küçük kullanıcı değerlendirmesi (#48) | Yapılmadı | Dışarıdan katılımcı gerektiriyordu; süre yetmedi |
| Yayın/sunum | Yok | Ders projesi |
| Demo videosu (#51) | Tamamlandı: `sivas_900`, tam sistem çıktısı (16 betimleme, adlı altyazı); telif nedeniyle depoda yoktur, Google Drive'da paylaşıldı (bağlantı bölüm 5'te); iki ekran görüntüsü Şekil 11–12'dedir | |
| Veri paketi (#52) | Tamamlandı: `dataset/tvacc-tr-ad-v1` (GitHub, CC BY-NC 4.0) | Videosuz, YouTube kimliği + başlangıç saniyesiyle |
| KAPI 2 deneyleri (AS1, AS2) | AS1, AS2 ve ablasyon tamamlandı; AS2/ablasyonda M1/M2 çıkarmak referans örtüşmesini düşürmedi (bölüm 3.11) | AS1'de birleşim insan alt kümesinde kesinliği düşürdü, eşik ayarı kazanç getirmedi |

### 3.15. Üretken yapay zekâ araçlarının kullanımı

Bu bölüm iki ayrı kullanımı birbirinden ayırır.

**A. Projenin geliştirilmesinde kullanılan üretken YZ araçları** (geliştirme yardımcısı rolü):

*Tablo 21: Geliştirmede kullanılan üretken YZ araçları.*

| Araç | Ne için kullanıldı | Yürütücünün rolü |
|---|---|---|
| Claude Code | Planlama, kod yazımı, test, deney betikleri, istatistik analizi, literatür/fiyat araştırması, belge taslağı (bu rapor dahil) | Planı onaylar, sonuçları kontrol eder, kararları verir; tüm planlar `docs/plans/` altında kayıtlı |
| Antigravity / Gemini | İkinci bağımsız dil hakemi (SRL uzlaşısı), kod yazımı | Sonuçları kontrol eder |
| LLM hakemler (Claude, Gemini, Qwen, DeepSeek) | SRL çerçeve doğrulaması (#27), S3 puanlama paneli (228 satır), görsel kesinlik, olay yakalama, M3 dil hakemi (147 çıktı) | Bu hakem sonuçları insan yerine geçmez; sınırlılıklar bölüm 4.3'tedir |

Proje yürütücüsü tek kişidir; "her üyenin katkısı" bu nedenle tek kişiye aittir. Kod yazımı büyük ölçüde üretken YZ araçlarıyla yapılmış; yürütücü tasarım kararlarını, etiketlemeyi, insan puanlamasını, ön denemelerin geri bildirimini ve kabul/ret kararlarını üstlenmiştir. Deneylerin yürütülmesi ve sonuçların doğruluğu yürütücünün sorumluluğundadır.

**B. Sistemin kendi içinde çalışma zamanında kullandığı modeller** (ürünün parçası):

*Tablo 22: Sistemin çalışma zamanında ve deneylerde kullandığı modeller.*

| Bileşen | Model | Görev |
|---|---|---|
| Konuşma tanıma | WhisperX (Whisper), pyannote | Transkript ve konuşmacı ayrımı |
| Ses olayı | AST (AudioSet) | Ses olayı etiketi |
| Yüz | InsightFace `buffalo_l` | Yüz kümeleme |
| Aşama 1 VLM | Gemini 3.1 Pro (Vertex, ana); Qwen3-VL-Plus; GLM-4.6V-Flash (ücretsiz, deneme) | Olay günlüğü |
| Aşama 2 yazar | Gemini 3.1 Pro (ana); DeepSeek; qwen-plus | Betimleme yazımı |
| Sığdırma | DeepSeek (`deepseek-chat`, çalışan hat); TURNA + LoRA (yerel, yalnız AS3 deneyi) | Hece bütçesine sıkıştırma |
| SRL çıkarımı | DeepSeek | Yüklem–rol JSON |
| TTS | ElevenLabs `multilingual_v2` (İrem); Edge TTS (ölçüm); yazgi-tts (yedek) | Seslendirme |
| Uçtan uca karşılaştırma | Gemini 3.1 Pro, 3.8 Flash; qwen3.5-omni-plus, qwen3-omni-flash | Bölüm 3.12 |
| Gümüş etiketleme | Gemini 3.1 Pro (Vertex) | Altın verinin boş hücrelerini önceden doldurma (bölüm 3.2) |

Bu modeller ücretli API veya yerel ağırlıklardır; sürümler `configs/models.toml` içinde kayıtlıdır.

---

## 4. Sonuç

### 4.1. Ana bulgular

1. **Sistem çalışır.** Altı klibin tamamında transkript, boşluk, betimleme, sığdırma, seslendirme ve altyazı üretilir; KAPI 1 klibinde tek komutla 32/32 betimleme konuşmayla çakışmadan yerleşti (3 dk video için yaklaşık 10 dk işlem).
2. **M3: sıfır API ile LLM'lere yakın sığma.** Damıtılmış TURNA, `tts_only` tabanına karşı büyük ve anlamlı üstünlük sağlar (taşan boşluklarda 1,2× sığma %95,9 vs %53,1) ve büyük LLM tabanlarından anlamlı biçimde farklı değildir (denklik testi yapılmadı). Bedeli, ekle yoğunlaştırma ve zarf-fiil yerine kesmeye yönelmesi ve anlamı daha az korumasıdır: tam anlam korunumu %28,6 (`llm_fit` %63,3, `llm_best_of_n` %40,8), ağır anlam hatası %14,3'tür (%6,1 ve %0,0). TURNA yalnız bu deneyde sınanmıştır; çalışan hat sığdırmayı DeepSeek ile yapar.
3. **Metrik bulgusu.** Referans tabanlı metrikler Önem'le ilişkilidir ama Doğruluk'la değil; SRL V0, keşifsel birleşik kümede (57 satır; ana kümede değil) chrF3 sabit tutulduğunda ek bilgi taşıyan tek metrik olarak görünmüştür; ancak küçük örneklemde küme varyansı yüksektir. Otomatik metrikler (BERTScore, GPT-2 NLL) ağır olgusal hataları yakalamaz.
4. **LLM hakem yetersiz.** Üç hakem de 0,67 eşiğine ulaşmadı; LLM puanları insan puanının yerine kullanılmadı.
5. **İnsan–insan uyuşması da düşüktür.** Doğruluk α=0,53, Önem 0,52; tek doğru betimleme yoktur. SRL F1'de insan–insan tavanı 19 boşlukta 0,44'tür; bölüm 3.7'deki güncel sistem (S2) 0,24 ile tavanın yaklaşık %56'sındadır (ana kümede %48, ön denemede %61).
6. **İki aşamalı hat lehine keşifsel işaret.** Yürütücünün puanladığı 12 boşlukta üç sistem ayırt edilemedi ve en gelişmiş sistem (S2) Anlaşılırlıkta en düşük puanı aldı; bu son bulgu ikinci puanlayıcıda yinelenmedi. İki kişinin ortak puanladığı 15 boşlukta Doğruluk iki aşamalı sistemlerde tabandan yüksektir (S0 3,07; S1 4,40; S2 4,47), ancak örneklem küçük ve çözümleme keşifseldir (bölüm 3.7). S2 ile S1 arasında fark saptanmadı.
7. **Uçtan uca modeller** boşluk listesi verilince insan alt kümesinde Gemini 3.1 Pro hece bütçesine tam uyar ama dolu referanslı boşlukların %9'unu boş bırakır (tüm 137 boşlukta 17 boşluk); Qwen-Omni modellerinde sığma insan alt kümesinde 0,80–0,88, tüm boşluklarda 0,55–0,74'tür ve her boşluğu doldururlar. Serbest koşulda diyalog çakışması %6–21'dir.
8. **Modüler hat ve uçtan uca modeller ayırt edilemedi (insan alt kümesi).** Güncel `tam` koşusu uçtan uca modellere göre yalnız chrF'de birincidir (0,226). BERTScore'da qwen3.5-omni-plus (0,562'ye karşı 0,607); SRL F1'de (0,106'ya karşı 0,120), doğru susmada (0,54'e karşı 0,69) ve hece sığmada (0,98'e karşı 1,00) Gemini 3.1 Pro öndedir. Eski modüler çıktı örtüşme metriklerinde biraz daha yüksektir (BERTScore 0,619; SRL F1 0,124) ama doğru susması zayıftır (0,15). Farklar küçük, tek koşu ve güven aralıksızdır. Gümüş referanslarda sıralama Gemini lehine kayar (öz-referans uyarısı).
9. **Karakter adlandırma (AS1).** Birleşim (diyalog + kadro fotoğrafı) kapsamı artırır (0,48 → 0,79) ama insan alt kümesinde kesinliği düşürür (0,31 → 0,19). Altın transkript ve diarizasyon diyalog kesinliğini 0,24'ten 0,69'a çıkarır, yani ASR ve konuşmacı ayrımı hataları yanlış ad üretir; ancak duyarlılık altın girdiyle bile 0,16'da kalır, asıl sınır adlandırmanın kendisidir. Kadro fotoğrafı olmayan karakterler (yerdekiler, bavul) adlandırılamaz. Eşik ayarı kazanç getirmedi.
10. **Diyalog bağlamı (AS2) ve modül katkıları (ablasyon):** İnsan alt kümesinde (n=43) M1 veya M2'yi kaldırmak chrF ve SRL F1'i düşürmedi, artırdı (`m2siz` chrF +0,035, p=0,029; `m1siz` +0,050, p=0,054); BERTScore farkları anlamlı değildir ve tüm boşluklarda (n=112) hiçbir fark anlamlı değildir. Hipotez desteklenmedi; olası nedenler AS1'deki adlandırma hatası ve genel ifadeli insan referanslarıdır, `m2siz` p değeri Bonferroni sonrası anlamlı değildir (bölüm 3.11). M3'ün etkisi bu ablasyonla ölçülemedi, çünkü `tam` koşusunda hiçbir metin sığdırma gerektirmedi.
11. **ASR ve ses olayı:** WhisperX WER'i insan altın alt kümesinde 0,141 (CER 0,075), gümüşte 0,185; konuşmacı doğruluğu klip başına 0,30–0,91 (`sivas_3000`'de sistem tek konuşmacı buldu); ses olayı test F1 0,214 ve eşik ayırt edici değil (bölüm 3.11).

### 4.2. Hipotezlerin durumu

*Tablo 23: Beklentiler ve durumları.*

| Beklenti | Durum |
|---|---|
| İki aşamalı hat tek aşamalıdan iyidir | Keşifsel işaret var, kanıtlanmadı: iki puanlayıcının ortak 15 boşluğunda Doğruluk daha yüksek (S0 3,07; S1 4,40; S2 4,47); yürütücünün 12 boşluğunda fark anlamlı değil, olay yakalamada fark gürültü düzeyinde (S0 0,64; S2 0,60) |
| Daha gelişmiş sistem insan puanında üstündür | Desteklenmedi (örneklem küçük) |
| SRL metriği yüzeysel metriklerden fazlasını yakalar | Kısmen doğrulandı (bağımsız 21 satırda ve birleşikte kısmi korelasyonla; ana kümede anlamlı değil) |
| BERTurk SRL gerekir | Gerekmedi |
| Birleşim (diyalog + fotoğraf) karakter adlandırmada tek başına kaynaklardan iyidir (AS1) | Kapsamda desteklendi, kesinlikte desteklenmedi (insan alt kümesi) |
| Uçtan uca çok kipli model modüler hattın yerini alır | Tek koşuda ayırt edilemedi: güncel modüler hat yalnız chrF'de önde; BERTScore'da qwen3.5-omni-plus, SRL F1, hece sığma ve doğru susmada Gemini 3.1 Pro önde; farklar küçük |
| Diyalog bağlamı ve M1/M3 betimlemeyi iyileştirir (AS2, ablasyon) | Desteklenmedi: insan alt kümesinde M1/M2 çıkarılınca chrF ve SRL F1 düşmedi, arttı; tüm boşluklarda fark yok; tek koşu. M3 bu koşuda devreye girmediği için sınanmadı |
| Gömme tabanlı yüklem eşlemesi V0'dan iyidir | Reddedildi |
| LLM hakem insan puanının yerine geçer | Desteklenmedi (α eşiğin altında) |
| Küçük TURNA, API'siz LLM tabanıyla yarışır | Sığmada doğrulandı; anlam korunumunda geride (tam korunum %28,6; `llm_fit` %63,3) |

### 4.3. Sınırlılıklar

- **Geliştirme/test karışması:** AS1, ablasyon ve uçtan uca tablolarındaki "insan alt kümesi" geliştirme klibi `sivas_900` ile test kliplerini birlikte içerir (AS1'de 67 segmentin 53'ü; ablasyon ve uçtan uca kıyasta 43 dolu boşluğun 12'si ve 13 boş boşluğun 12'si `sivas_900`'dendir). Modüler hattın istem ve model seçimleri ile AS1'in eşik taraması `sivas_900`'ün de olduğu geliştirme kliplerinde yapılmıştır; insan alt kümesi sonuçları bu nedenle modüler hat lehine yanlı olabilir. "Doğru susma" neredeyse tümüyle bu klipte ölçülmüştür. Sonuçlar test sonucu olarak okunmamalıdır. Yalnız test kliplerindeki 31 dolu boşlukta da sonuç aynı yöndedir: güncel hat uçtan uca modellere göre chrF'de birincidir (0,233); BERTScore'da qwen3.5-omni-plus'ın (0,623'e karşı 0,579), SRL F1'de Gemini 3.8 Flash'ın (0,121'e karşı 0,117) gerisindedir (`eval_systems.json` içindeki boşluk kayıtlarından).
- **Örneklem:** Altı klip, 137 boşluk; yürütücü puanı yalnız 12 boşluk (36 satır). Korelasyon p-değerleri bootstrap dışında yönlendiricidir. Kısa boşluk alt kümesi n=13'tür.
- **Tek yapım ağırlığı:** Sivas yapımı iki klipte yer alır (geliştirme ve test); test kümesinde tür çeşitliliği sınırlıdır.
- **Hibrit altın veri:** Yalnız `sivas_900` ve `bavul` tamamen insan etiketlidir; diğer dört klipte boş hücreler Gemini 3.1 Pro ile "gümüş" doldurulmuştur (insan: transkript 70, betimleme 56, boşluk karakteri 47, ses olayı 13 kayıt; gümüş: 94 / 81 / 90 / 22). Gümüş etiketler insan doğrulamasından geçmemiştir ve Gemini tabanlı sistemleri kayırabilir; ana sonuçlar insan alt kümesindedir. İnsan alt kümesi AS1'de 67 segment ve ağırlıkla tek klip (sivas_900), uçtan uca kıyasta 56 boşluk (13'ü `(boş)`) olduğundan klip bazında çıkarım yapılamaz ve güven aralığı verilmemiştir.
- **Tek insan referansı** ana kümede; ikinci referans yalnız 19 boşluk için. SRL çıkarımının insan doğrulaması yoktur.
- **Rubrik sürümü değişti:** Ön deneme (21 satır) ve asıl puanlama farklı rubrik sürümleriyle yapıldı; α değerleri doğrudan kıyaslanmaz.
- **Puanlayıcı körlüğü:** Sistem adı gizliydi ancak üslup sistemi ele verebilir.
- **LLM etiket bağımlılığı:** M3 strateji etiketleri ve SRL hakem sonuçları LLM tabanlıdır.
- **TTS motor farkı:** Sığma ölçümleri Edge TTS ile yapıldı; ElevenLabs'te hız/duraklama farklı olabilir.
- **Boşluk tespiti:** Her ≥1 sn sessizlik aday olur; gereksiz betimleme önem kapısı olmadan üretilir.
- **Ses olayı:** Bağırma/fısıltı skorları düşük; AST eşikleri altın ses olayı etiketleriyle (13 insan, 22 gümüş olay) sınandı: test F1 0,214, eşik taraması ayırt edici değil; ses kümesi çok küçüktür.
- **Konuşmacı ayrımı** bazı kliplerde zayıf; AS1'de altın transkriptle diyalog kesinliği 0,24'ten 0,69'a çıktı, yani yanlış adların bir bölümü ASR/diarizasyondan gelir (duyarlılık altın girdiyle de 0,16'da kalır); WER insan alt kümesinde 0,141, gümüşte 0,185; konuşmacı doğruluğu klip başına 0,30–0,91, `sivas_3000`'de sistem tek konuşmacı buldu.
- **Kadro fotoğrafı eksikliği:** Yerdekiler ve Bavul'da adlı yüz yok.
- **Kör akıcılık puanlaması** (60 satır) yapılmadı. Küçük kullanıcı değerlendirmesi (#48) de yapılmadı.
- **Modüler hat çıktıları** tek koşudur, güven aralığı yoktur. Eski çıktı geliştirme sürecinde üretilmiştir ve `cd` klibini içermez (134 boşluk); güncel `tam` koşusu altı klibi kapsar.
- **AS1 eşik ayarı** dev'in tek insan klibine ve gümüş bir klibe dayanır; kazanç getirmedi.
- **Uçtan uca koşul farkı:** Qwen modellerine video 10 MB base64 sınırı nedeniyle 360p/10 fps verildi, Gemini orijinali aldı; `qwen3-omni-flash` 2×90 sn parçalandı. Qwen sonuçları bu nedenle model kalitesinden çok girdi kalitesini de yansıtabilir.
- **Uçtan uca karşılaştırma** aynı model sürümü ve tek koşuya dayanır; maliyetler token oranı varsayımlarıyla ön hesaplanmış, gerçekleşen değerler `usage` alanından alınmıştır.
- **Ablasyonun `tam` koşulu AS1'deki adlandırma hatasını içerir** (ör. `sivas_900`'de öğretmenin "Aslan" diye adlandırılması); yeniden koşu yapılmadı. Ablasyon tek koşu, insan alt kümesi n=43'tür ve çoklu karşılaştırma düzeltmesi yoktur.

### 4.4. Gelecek çalışma

Önem kapısı ile gereksiz betimlemenin atılması; TURNA damıtma verisinin ekle yoğunlaştırma ve `-arak/-ken → -ıp` örnekleriyle zenginleştirilmesi ve karşıt örneklerle (özne-yüklem kaynaşması, renk değişimi) güçlendirilmesi; SRL'de bağlamlı yüklem eşlemesi; daha çok insan etiketli klip ve puanlayıcı (gümüş etiketlerin insanca doğrulanması); hedef kullanıcılarla (görme ve işitme engelli izleyiciler) küçük bir değerlendirme; karakter adlandırmanın duyarlılığını artırma (AS1) ve ASR/diarizasyon iyileştirmesi; ElevenLabs sesiyle sığma ölçümü.

---

## 5. Çıktılar (Yayınlar, sunumlar vb.)

- **Yayın / sunum:** Yok. Dersin kuralları gereği sunum yapılmayacaktır.
- **Kod deposu:** https://github.com/fakbayrak/turkce-video-erisilebilirlik (kök `README.md`: kurulum, çalıştırma adımları, bağımlılıklar, veri erişim yolu). Videolar ve kadro fotoğrafları depoda yoktur.
- **Veri paketi `tvacc-tr-ad-v1` (videosuz, zaman damgalı etiketler):** GitHub deposunda `dataset/` altında; 6 klip, 990 sn, 164 transkript segmenti, 137 betimleme boşluğu, 35 ses olayı, 19 boşlukta ikinci insan referansı; her kayıtta `source` (`human` / `silver_vlm`); lisans CC BY-NC 4.0; atıf: Akbayrak, F. (2026). Videolar ve kadro fotoğrafları pakette yoktur, indirme komutları README'dedir.
- **Demo videosu (sesli betimleme + ayrıntılı altyazı):** `sivas_900` klibi, 183 sn, tam sistem çıktısı; telif nedeniyle depoda yer almaz. Bağlantı: https://drive.google.com/file/d/1yk7wVtYD6MdO10Zv_TBmFeOOVZ-hzJLs/view

![Şekil 11: Demo videosundan bir kare: sesli betimleme anı (0:03; seslendirilen betimleme: "Aslan taş duvarın ardından karşıdaki eve bakıyor.").](sekiller/demo_kare_1.png)

Şekil 11, sistemin boşluğa yerleştirdiği betimleme anını gösteren ekran görüntüsüdür.

![Şekil 12: Demo videosundan bir kare: konuşmacı adlı altyazı ("ASLAN: Ne oldu lan?"). Bu satırı gerçekte öğretmen söylüyor; AS1'de açıklanan adlandırma hatası (bölüm 3.11) altyazıya da yansıyor.](sekiller/demo_kare_2.png)

Şekil 12, M1 ile adlandırılmış konuşmacılı ayrıntılı altyazıyı gösterir.
- **Etiketleme kılavuzu ve puanlama rubriği:** `docs/etiketleme_kilavuzu.md`, `docs/s3_puanlama_rubrigi.md`.
- **Teknik raporlar:** `docs/rapor/s3_insan_degerlendirme.md`, `as3_m3_deney.md`, `m3_sikistirma_stratejileri.md`, `as1_karakter.md`, `s5_karsilastirma.md`; araştırma notu `docs/arastirma/2026-12-20-uctan-uca-cok-kipli.md`.
- **Eğitilmiş model:** M3 için TURNA üzerine eğitilen LoRA adaptörü Hugging Face'te herkese açık paylaşıldı: https://huggingface.co/Fakbayrak/turna-tr-ad-compress-lora (taban modelin koşulları gereği yalnız ticari olmayan akademik kullanım; model kartında eğitim verisi, sonuçlar ve sınırlılıklar).
- **Küçük kullanıcı değerlendirmesi:** Yapılmadı (dışarıdan katılımcı gerektiriyordu, süre yetmedi).

---

## 6. Proje ile ilgili harcama kalemleri hakkında ayrıntılı bilgi

Bu çalışma Doğal Dil İşleme dersi dönem projesi olarak yürütülmüştür; TÜBİTAK 2209-A başvurusunun sonucu rapor tarihinde henüz belli değildir ve projeye herhangi bir destek kullanılmamıştır. Aşağıda planlarda ve raporlarda kayıtlı API ve donanım kullanımı sıralanmıştır; yürütücünün kendi cebinden ya da kredi/kota karşılığı yapılan harcamalardır.

*Tablo 24: Harcama kalemleri.*

| Kalem | Kullanım | Tutar |
|---|---|---|
| ElevenLabs aboneliği | Seslendirme (TTS); KAPI 1 ve sonraki koşular, aylık 40 000 karakter kotası | 4 $ |
| Gemini API (kartla ödenen) | Betimleme deneme koşuları (Aralık başı, `gemini-3-pro` görsel girdi) | 5 $ |
| DeepSeek | Sığdırma, SRL çıkarımı, sentetik sıkıştırma verisi (1347 çift), M3 tabanları ve AS3 (130 çağrı) | 1 $ |
| Qwen (DashScope) | VLM betimleme, S3 LLM paneli (76 çağrı), M1/M2 kıyasları, #46 Qwen-Omni koşuları | 1 $ (çağrıların çoğu DashScope ücretsiz kotası içinde kaldı) |
| Vertex AI (Gemini 3.1 Pro / 3.8 Flash) | S3 betimleme, LLM paneli, #46 (1,20 $), ablasyon (24 koşu, tahmini 9,9 $), gümüş etiketleme | GCP ücretsiz kredisinden; nakit harcama yok |
| Donanım | Dizüstü bilgisayar, RTX 5070 Laptop 8 GB | Mevcut; harcama yok |
| Yerel modeller (WhisperX, AST, InsightFace, TURNA, yazgi) | Açık ağırlıklı modeller | 0 $ |

Uçtan uca karşılaştırmanın (#46) model başına maliyeti ayrıca kayıtlıdır: Gemini 3.1 Pro 0,96 $, Gemini 3.8 Flash 0,24 $, qwen3.5-omni-plus 0,87 $, qwen3-omni-flash 0,44 $ (toplam 2,51 $; Gemini kısmı Vertex kredisinden).

Toplam nakit harcama: **11 $** (ElevenLabs 4, Gemini 5, DeepSeek 1, Qwen 1).

---

## Kaynakça

Yazar–yıl biçimi; üç ve daha fazla yazarda "vd." Künyeler web kaynaklarından doğrulanmıştır (`docs/arastirma/2026-12-20-kaynakca-dogrulama.md`). MEANT için DOI, ArcFace için CVPR DOI'si, LoRA (ICLR 2022) ve Whisper (ICML 2023) için venue bilgisi kaynak sayfalarından teyit edilemediğinden yalnızca bağlantı verilmiştir.

**Sesli betimleme ve çok kipli modeller**
- Anderson, P. vd. (2016). SPICE: Semantic propositional image caption evaluation. *ECCV 2016*, LNCS 9909, 382–398. https://doi.org/10.1007/978-3-319-46454-1_24
- Gupta, A. vd. (2026). From visual cues to spoken narration: Rethinking audio description (Cue2Narrate). *EMNLP 2026*, 9913–9938. https://aclanthology.org/2026.emnlp-main.432/
- Han, T. vd. (2023a). AutoAD: Movie description in context. *CVPR 2023.* https://arxiv.org/abs/2303.16899
- Han, T. vd. (2023b). AutoAD II: The sequel – Who, when, and what in movie audio description. *ICCV 2023.* https://arxiv.org/abs/2310.06838
- Han, T. vd. (2024). AutoAD III: The prequel – Back to the pixels. *CVPR 2024.* https://arxiv.org/abs/2404.14412
- Lo, C. ve Wu, D. (2011). MEANT: An inexpensive, high-accuracy, semi-automatic metric for evaluating translation utility based on semantic roles. *ACL-HLT 2011*, 220–229. https://aclanthology.org/P11-1023/
- Soldan, M. vd. (2022). MAD: A scalable dataset for language grounding in videos from movie audio descriptions. *CVPR 2022.* https://arxiv.org/abs/2112.00431
- Venugopalan, S. vd. (2026). Mind the gap (MTG-AD): Dataset and fine-grained evaluation for end-to-end inline audio descriptions. *NeurIPS 2026* (Evaluations & Datasets Track). arXiv:2610.39955. https://arxiv.org/abs/2610.39955
- Xie, J. vd. (2024). AutoAD-Zero: A training-free framework for zero-shot audio description. *ACCV 2024*, 2265–2281. https://openaccess.thecvf.com/content/ACCV2024/html/Xie_AutoAD-Zero_A_Training-Free_Framework_for_Zero-Shot_Audio_Description_ACCV_2024_paper.html
- Xie, J. vd. (2025). Shot-by-Shot: Film-grammar-aware training-free audio description generation. *ICCV 2025.* arXiv:2504.01020. https://arxiv.org/abs/2504.01020

**Ses, görüntü ve dil modelleri**
- Bai, S. vd. (2025). Qwen3-VL technical report. arXiv:2511.21631 (ön baskı). https://arxiv.org/abs/2511.21631
- Bain, M. vd. (2023). WhisperX: Time-accurate speech transcription of long-form audio. *Interspeech 2023.* https://arxiv.org/abs/2303.00747
- Bredin, H. vd. (2020). Pyannote.audio: Neural building blocks for speaker diarization. *ICASSP 2020.* https://doi.org/10.1109/ICASSP40776.2020.9052974
- Deng, J. vd. (2019). ArcFace: Additive angular margin loss for deep face recognition. *CVPR 2019.* https://arxiv.org/abs/1801.07698
- Gemmeke, J. F. vd. (2017). Audio Set: An ontology and human-labeled dataset for audio events. *ICASSP 2017.* https://doi.org/10.1109/ICASSP.2017.7952261
- Gong, Y. vd. (2021). AST: Audio Spectrogram Transformer. *Interspeech 2021*, 571–575. https://doi.org/10.21437/Interspeech.2021-698
- Google DeepMind (2026). Gemini 3.1 Pro model card. https://deepmind.google/models/model-cards/gemini-3-1-pro/
- Hu, E. J. vd. (2022). LoRA: Low-rank adaptation of large language models. arXiv:2106.09685. https://arxiv.org/abs/2106.09685
- Radford, A. vd. (2023). Robust speech recognition via large-scale weak supervision. arXiv:2212.04356. https://arxiv.org/abs/2212.04356
- Reimers, N. ve Gurevych, I. (2019). Sentence-BERT: Sentence embeddings using Siamese BERT-networks. *EMNLP-IJCNLP 2019.* https://doi.org/10.18653/v1/D19-1410
- Schweter, S. (2020). BERTurk – BERT models for Turkish (yazılım, v1.0.0). Zenodo. https://doi.org/10.5281/zenodo.3770924
- Uludoğan, G. vd. (2024). TURNA: A Turkish encoder-decoder language model for enhanced understanding and generation. *Findings of ACL 2024.* arXiv:2401.14373. https://arxiv.org/abs/2401.14373
- Xu, J. vd. (2025). Qwen3-Omni technical report. arXiv:2509.17765 (ön baskı). https://arxiv.org/abs/2509.17765

**Türkçe ilgili çalışmalar**
- Citamak, B. vd. (2021). MSVD-Turkish: A comprehensive multimodal dataset for integrated vision and language research in Turkish. *Machine Translation.* https://doi.org/10.1007/s10590-021-09276-y
- Soğukpınar Gül, Ö. ve Sayar, A. (2026). Transforming frame-based video descriptions into text using large language models. *Gazi Univ. J. Sci. Part A, 13*(1). https://doi.org/10.54287/gujsa.1839173

**Değerlendirme ve istatistik**
- Krippendorff, K. (2011). Computing Krippendorff's alpha-reliability. *Departmental Papers (ASC)*, University of Pennsylvania. https://repository.upenn.edu/asc_papers/43
- McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. *Psychometrika, 12*(2), 153–157. https://doi.org/10.1007/BF02295996
- Papineni, K. vd. (2002). BLEU: A method for automatic evaluation of machine translation. *ACL 2002.* https://doi.org/10.3115/1073083.1073135
- Popović, M. (2015). chrF: Character n-gram F-score for automatic MT evaluation. *WMT 2015*, 392–395. https://doi.org/10.18653/v1/W15-3049
- Zhang, T. vd. (2020). BERTScore: Evaluating text generation with BERT. *ICLR 2020.* https://arxiv.org/abs/1904.09675

**Araçlar ve veri** (sürüm ve bağlantılar `requirements.lock.txt` ve `configs/models.toml` içindedir): PySceneDetect, InsightFace (`buffalo_l`), `ytu-ce-cosmos/turkish-gpt2` (Hugging Face), edge-tts, ElevenLabs API, Google Vertex AI, Alibaba Model Studio (DashScope), DeepSeek API, ffmpeg. Klip kaynakları: ilgili yapımların resmî YouTube kayıtları (video kimlikleri `data/annotations/splits.json` ve `data/cast/*/cast.json` içindedir). Sivas (2014): Kaan Müjdeci resmî kanalı.
