# Veri Kümesi ve Altın Referans Etiketleme Kılavuzu

**Belge Sürümü:** v1.0 (`2026-12-19`) · **Kapsam:** `#17` (Etiketleme Kılavuzu)  
**İlgili Görevler:** `#16`, `#19`, `#20`, `#21`, `#33`, `#34`, `#35`, `#36`, `#37` (AS1), `#43` (AS2), `#52`

Bu kılavuz; Türkçe sesli betimleme (AD), karakter/konuşmacı kimliklendirme ve ses olayı etiketleme çalışmalarında insan etiketleyicilerin ve altın referans (`gold`) veri paketlerinin tutarlı, doğrulanabilir ve tekrarlanabilir biçimde üretilmesi için hazırlanmıştır.

---

## 0. Amaç, Kapsam ve Genel İlkeler

### 0.1. Hizmet Edilen Görevler
Bu kılavuz aşağıdaki iş paketlerinin ortak standardını tanımlar:
- **Referans Sesli Betimleme (AD):** `#19` (P1 altın referans yazımı), `#20` (altın veri seti derleme), `#21` (ikinci bağımsız etiketleyici ve insan–insan tavanı), `#43` (AS2 referans tabanlı değerlendirme).
- **Karakter ve Konuşmacı Etiketleme:** `#20` (altın karakter katmanı), `#33`–`#36` (diyalogdan ve yüz/kıyafetten adlandırma ölçümleri), `#37` (AS1 adlandırma başarımı).
- **Ses Olayı Etiketleme:** `#16` (AST ses olayı eşik doğrulaması ve altyazı `[etiket]` gösterim değerlendirmesi).
- **Veri Seti Paketleme:** `#52` (telifsiz, zaman damgalı altın veri kümesi dağıtımı).

### 0.2. `dev` / `test` / `reserve` Ayrımı ve Veri Sızıntısı Yasağı
Klipler `data/annotations/splits.json` dosyasında üç kümeye ayrılmıştır:

| Küme | Klipler | Kullanım Amacı |
|---|---|---|
| `dev` | `sivas_bzOjtoGhtqM_900`, `cd_8qpR3Xbqq6A_1416`, `yerdekiler_huqBz7K8REQ_180` | Kural geliştirme, eşik ayarı ve bu kılavuzdaki tüm örnekler |
| `test` | `sivas_bzOjtoGhtqM_3000`, `bavul_hYKtmYgIqZo_30`, `teamul_3HFwnZfNlSs_300` | **Yalnızca ölçüm içindir**; kural/ayar belirlemede örnek alınmaz |
| `reserve` | `azad_sJ88qm8SaJ4_300`, `babamin_4sF4KLj9qYg_300`, `zeytin_wtBOL4AnGC4_60` | Yedek havuz |

**Zorunlu ilke:** Kılavuz geliştirme, yeni etiketleyici eğitimi ve kural tartışmalarında yalnızca `dev` kliplerinden örnek verilir. `test` kliplerine etiketleme yapıldığında içerikleri ayar/örnek havuzuna geri beslenmez.

### 0.3. Zaman Damgası Standardı ve Dönüşüm Kuralı
Klip adları `{yapim}_{youtube_id}_{ofset_sn}` biçimindedir (ör. `sivas_bzOjtoGhtqM_900` için YouTube kimliği `bzOjtoGhtqM`, ofset `900` sn = `15:00`; `cd_8qpR3Xbqq6A_1416` için ofset `1416` sn = `23:36`; `yerdekiler_huqBz7K8REQ_180` için ofset `180` sn = `03:00`).

İki zaman ekseni arasında kesin ayrım yapılır:
1. **Makine dosyaları** (`.gaps.json`, `.json`, `.sounds.json`, `.characters.json`, `.sounds_gold.json`): Klip başlangıcını `0.0` kabul eden **klip içi saniye** (ondalık) kullanır.
2. **İnsan çalışma sayfaları** (`.xlsx` tabloları): Etiketleyicinin YouTube zaman çubuğunda doğrudan yer bulabilmesi için **filmdeki saat** kullanılır (`Başlangıç (filmde)`, `Bitiş (filmde)`). `scripts/s3_referans_sablon.py` ve `scripts/s3_puanlama.py` içindeki `ts()` işlevi zamanı `DD:ss.o` (`01:00.0` gibi) biçiminde yazar; bir saati aşan yapımlarda insan okumasında `SS:DD:ss` karşılığı esas alınır.

**Dönüşüm formülü:**
```text
klip_sn = film_sn - ofset_sn
film_sn = ofset_sn + klip_sn
```
YouTube bağlantısı oluşturulurken (`scripts/s3_referans_sablon.py`) etiketleyiciye 3 saniyelik bağlam payı bırakılır: `yt_sec = max(0, int(round(film_sn, 1)) - 3)` (`https://www.youtube.com/watch?v={youtube_id}&t={yt_sec}s`).

### 0.4. Bağımsızlık, Belirsizlik ve Sürümleme
- **Bağımsızlık:** İki etiketleyici aynı klibi veya boşluğu etiketlerken birbirinin yanıtını görmez.
- **Tahmin yasağı ve `Not` alanı:** Görüntü veya seste tereddüt varsa uydurma yapılmaz; ilgili belirsizlik `Not` (veya JSON'da `not`) alanına kısa gerekçeyle yazılır.
- **Sürümleme:** Her tamamlanan etiket dosyasının üst bilgisinde veya sürüm notunda kılavuz sürümü (`v1.0`), etiketleyici kodu ve tarih tutulur; kural değişikliğinde eski sürüm üzerine yazılmadan yeni sürüm oluşturulur.

---

## 1. Referans Sesli Betimleme (AD) Etiketleme (`#19`, `#20`, `#21`)

Bu bölüm `docs/s3_puanlama_rubrigi.md` ve `scripts/s3_referans_sablon.py` yönergeleriyle tam uyumludur.

### 1.1. Yazım İlkeleri
1. **Zaman ve kişi:** Şimdiki zaman ve 3. tekil şahıs kullanılır (*"giriyor"*, *"bakıyor"*, *"asıyor"*).
2. **Nesnel ve yorumsuz dil:** Ekranda görülmeyen niyet, iç ses veya kesinleşmemiş duygu tahminleri (*"öfkeden kuduruyor"*, *"pişman olmuş gibi"*) yazılmaz; bunun yerine görünen yüz ifadesi, bakış veya hareket (*"kaşlarını çatıyor"*, *"başını öne eğiyor"*) aktarılır.
3. **Kısalık ve hece sınırı:** Metin **1–2 kısa cümle** olmalıdır. `Hece sınırı` sütunundaki değer kesinlikle aşılmaz.
   - Bu sınır `scripts/s3_referans_sablon.py` tarafından `src/tvacc/gaps.py` içindeki `capacity(duration, "eleven", fast=True)` çağrısıyla hesaplanır: `max(0, min(30, int((sure - 0.15) * 4.6 * 1.2)))` (tek betimleme üst sınırı `MAX_DESC_SYL = 30` hece).
   - **Hece sayımı (`count_syllables`):** Türkçedeki ünlü harf sayısı (`a, e, ı, i, o, ö, u, ü, â, î, û`) hece sayısını verir. Sayılar ve ünlüsüz büyük harf kısaltmalar okunuşlarıyla sayılır (ör. `"TV"` → `"te ve"`, 2 hece).
4. **Diyalog tekrarı yasağı:** Konuşmada zaten duyulan bilgi (ör. *"Ne oldu?"* diyen karakterin ağzından duyulan soru) betimlemede tekrarlanmaz.
5. **Ekran yazısı / tabela:** Yalnızca hikâyeyi veya sahne anlamını taşıyan yazılar (yer/zaman başlığı, mektup, mesaj, belirleyici tabela) kısaca aktarılır; arka plandaki önemsiz yazılar okunmaz.
6. **`(boş)` kuralı:** Boşlukta görme engelli izleyiciye aktarılması gereken kayda değer bir görsel eylem, mekân/kişi değişimi veya anlatısal ayrıntı yoksa hücre zorla doldurulmaz; hücreye tam olarak **`(boş)`** yazılır (`docs/s3_puanlama_rubrigi.md` Bölüm 4 ve `YONERGE_LINES_P2` madde 8).
7. **Önem önceliği:**
   `Hikâye / olay akışını belirleyen eylem` **>** `Mekân veya kişi değişimi` **>** `İkincil arka plan ayrıntısı`.

### 1.2. Karakter Adlandırma Kuralı (S3 vs. `#19/#20` Altın Referansları)
- **M1 öncesi S3 puanlaması bağlamı:** S3 insan puanlamasında sistemlerde M1 (karakter adlandırma) henüz yoktu; bu nedenle `s3_puanlama_rubrigi.md` Bölüm 6'da kişi adı yerine `"adam"`, `"kadın"` denmesi hata sayılmamıştı.
- **`#19/#20` altın referansları ve M1 sonrası (`#37` AS1 / `#43` AS2):**
  1. Karakter `data/cast/<yapim>/cast.json` kadrosunda yer alıyorsa ve filmde/sahnede kimliği izleyici tarafından artık biliniyorsa (veya sahne bağlamında tanınan ana karakterse) **`cast.json` içindeki kanonik `ad` birebir kullanılır** (ör. `"Aslan"`, `"Şahin"`, `"Haluk"`, `"Meltem"`, `"Baba"`, `"Oğlu"`).
  2. Kadro dışı veya sahnede kimliği henüz tanınmamış kişiler için kısa, ayırt edici **görsel tanım** kullanılır (ör. `"bıyıklı adam"`, `"başörtülü kadın"`, `"küçük çocuk"`).
  3. **İkinci etiketleyici (`#21`) notu:** Eğer `#21` oturumu S3 şablonu (`s3_referans_sablon.py --p2`) ile kadro listesi verilmeden uygulanıyorsa `YONERGE_LINES_P2` madde 5 gereği görsel tanım kullanımı geçerlidir; `#20` altın paketinde ise kadro adları yukarıdaki 1. maddeye göre kanonik biçime hizalanır.

### 1.3. İyi ve Kötü Örnek Tablosu (`dev`: `sivas_bzOjtoGhtqM_900`)
Aşağıdaki tüm örnekler `dev` klibi `sivas_bzOjtoGhtqM_900` içindeki doğrulanmış anlara (`docs/s3_puanlama_rubrigi.md` ve `data/annotations/sivas_bzOjtoGhtqM_900.events.json`) dayanmaktadır:

| Zaman (Klip / Film) | Hece Sınırı | Kötü Örnek | Neden Kötü? | İyi Örnek (Hece) | Neden İyi? |
|---|---:|---|---|---|---|
| `05.0–10.0` (`15:05.0–15:10.0`) | 26 | *"Sakallı adam pencereden dışarı bakıp çocuğa yöneliyor."* | **Doğruluk hatası:** Adam pencereden değil avludan bakıyor; sakallı değil bıyıklı (`s3_puanlama_rubrigi.md`, `[4–9]`). | *"Evden çıkan bıyıklı adam çocuğa bakıyor."* (15 hece) | Olay `E2`'yi nesnel ve doğru verir; hece sınırına rahatça sığar. |
| `96.9–104.6` (`16:36.9–16:44.6`) | 30 | *"Adam yıkık duvarların arasında yürüyor."* | **Ayrıntı abartısı:** Duvarlar yıkık değil, yalnızca dış cephesi hasarlı (`s3_puanlama_rubrigi.md`, `[89–105]`). | *"Adam dış cephesi hasarlı duvarların önünden yürüyor."* (19 hece) | Görüneni abartmadan, şimdiki zamanda ve açık biçimde aktarır. |
| `104.6–111.4` (`16:44.6–16:51.4`) | 30 | *"Bıyıklı adam kahverengi bir atın yanından geçiyor."* | **Eksik önem:** Cümle doğru ama asıl anlatısal an (adamın geçerken ata eliyle dokunması, olay `E4`) atlanmış (`Önem 3`). | *"Bıyıklı adam geçerken kahverengi atı sıvazlıyor."* (18 hece) | Eylemi ve atla kurulan teması (`E4`) tek cümlede yakalar. |
| `133.1–137.5` (`17:13.1–17:17.5`) | 23 | *"Karanlıkta sobada ateş yakan el seçilir."* | **Anlaşılırlık sorunu:** Kimin eli olduğu belirsiz, `"seçilir"` yapısı yapay (`s3_puanlama_rubrigi.md`, `[132–138]`). | `[125–132]` örneği: *"Bıyıklı adam içeri giriyor, at dışarıda bekliyor."* (19 hece) | Özne açık, Türkçe doğal, tek dinlemede anlaşılır (`Anlaşılırlık 5`). |
| `164.2–168.1` (`17:24.2–17:28.1`) | 20 | *"İnek yeri eşeliyor, at başı eğik."* | **Önemsiz ayrıntı:** Hayvanlar ekranda olsa da aynı aralıktaki asıl olaylar (`E8` ot alma, `E10` ceket asma) kaçmış (`Önem 1`). | *"Bıyıklı adam ceketini asıyor."* (12 hece) | Eve dönen adamın yerleşmesini (`E10`) doğrudan aktarır (`Önem 5`). |
| Kayda değer eylem yok (genel) | — | *"Kapı aynı yerinde duruyor."* | **Zorla doldurma:** Yeni bir görsel bilgi yokken durağan arka plan tekrarlanmış. | `(boş)` | İzleyiciyi gereksiz anlatımla yormaz; doğru sessizlik bırakır. |

### 1.4. Dosya Biçimi ve Sütun Şeması
Çalışma kitapları `scripts/s3_referans_sablon.py` ile birebir uyumlu iki sekmeden oluşur:
- **`Yönerge` sekmesi:** Kısa kurallar listesi (`YONERGE_LINES` / `YONERGE_LINES_P2`).
- **`Referans` sekmesi (dosya açılışında aktif sekme):**

| Sütun | Ad (`HEADERS`) | Biçim / Açıklama |
|---|---|---|
| A | `Klip` | `{yapim}_{youtube_id}_{ofset_sn}` (ör. `sivas_bzOjtoGhtqM_900`) |
| B | `Boşluk` | `.gaps.json` içindeki tam sayı `id` (`0, 1, 2, ...`) |
| C | `Başlangıç (filmde)` | `ts(ofset + start)` (`DD:ss.o`) |
| D | `Bitiş (filmde)` | `ts(ofset + end)` (`DD:ss.o`) |
| E | `Süre (sn)` | `round(duration, 1)` |
| F | `Hece sınırı` | `capacity(duration, "eleven", fast=True)` |
| G | `Video (YouTube bağlantısı)` | `https://www.youtube.com/watch?v={id}&t={yt_sec}s` (3 sn geri paylı) |
| H | `Referans betimleme` | Etiketleyicinin yazdığı AD metni veya `(boş)` |
| I | `Not` | Belirsizlik, eşik/sahne kesimi veya ikincil açıklama |

**Önerilen dosya adları:**
- Tekil klip altın referansı: `data/annotations/<klip>.ref_ad.xlsx`
- Çoklu klip / puanlayıcı çalışma kitapları: `data/annotations/s3_referans_faruk.xlsx`, `docs/puanlayici2/s3_referans_puanlayici2.xlsx`

---

## 2. Karakter ve Konuşmacı Etiketleme (`#20`, `#37` AS1 Altını)

Bu katman, hem diyalog tabanlı konuşmacı çözümlemesini (`#34`, `#36`) hem de AD boşluklarındaki karakter varlığı/odak değerlendirmesini (`#33`, `#35`, `#37` AS1) besler.

### 2.1. Kanonik Kimlik Kaynağı
- Her yapım için tek kanonik kaynak `data/cast/<yapim>/cast.json` dosyasındaki `karakterler[*].ad` alanıdır.
- Büyük/küçük harf ve Türkçe karakterler **birebir** korunur:
  - `data/cast/sivas/cast.json`: `Aslan`, `Sivas`, `Şahin`, `Öğretmen`, `Anne`, `Muhtar`, `Ayşe`, `Osman`, `Hasan`, `Baba`, `Ömer`
  - `data/cast/cd/cast.json`: `Haluk`, `Meltem`, `Duygu`, `Emre`, `Gül`, `Selami`, `Gönül`, `Kemal`, `Müzeyyen`
  - `data/cast/yerdekiler/cast.json`: `Baba`, `Oğlu`
- Yapımda geçen ama `cast.json`'da bulunmayan ikincil figüranlar ilk tespitte `cast.json`'a eklenmez; aşağıdaki özel kodlarla etiketlenir.

### 2.2. Özel Kodlar
| Kod | Ne Zaman Kullanılır? | Kural / Not Gereksinimi |
|---|---|---|
| `KadroDisi_1`, `KadroDisi_2`, ... | `cast.json`'da olmayan ama klipte bir veya birden çok kez görünen/konuşan kişi | Kişiye klip içinde sabit numara verilir; `kadro_disi_notlari` (veya `Not`) içinde kısa görsel tanım yazılır (ör. `KadroDisi_1: kahverengi ceketli köylü adam`). |
| `DisSes` | Ekranda görünmeyen ve kimliği kadrodaki bir karakterle eşleşmeyen konuşmacı (dış anlatıcı, radyo/TV sesi vb.) | Konuşan kişi kadrodan kesin tanınıyorsa `DisSes` değil kanonik ad + `gorunuyor: "hayir"` kullanılır. |
| `Kalabalik` | Bireyselleştirilemeyen grup konuşması veya aynı anda görünen ayırt edilemez topluluk | Tekil kişiler ayırt edilebiliyorsa ayrı adlar listelenir; yalnızca gerçek grup durumlarında kullanılır. |
| `Belirsiz` | Görüntü veya ses kesin biçimde ayırt edilemiyorsa | Tahmin yürütülmez; `not` alanında neden belirsiz olduğu (ör. karanlık, arkadan çekim, üst üste konuşma) belirtilir. |

### 2.3. İki Katmanlı Etiketleme Şeması

#### Katman A — Konuşmacı Etiketleme (Transkript Segmenti Bazlı, `#34` & `#36`)
`data/interim/<klip>.json` içindeki her konuşma segmenti için aşağıdaki alanlar doldurulur:
- `segment_id` *(int)*: Transkript segment sırası (`0, 1, 2, ...`).
- `start`, `end` *(float)*: Klip içi saniye.
- `konusmaci` *(str)*: Kanonik `ad` veya özel kod (`KadroDisi_N`, `DisSes`, `Kalabalik`, `Belirsiz`).
- `muhatap` *(str | null, opsiyonel)*: Sözün yöneltildiği kişi açıkça belliyse kanonik `ad` / özel kod; belirsiz veya genel ise `null`.
- `gorunuyor` *("evet" | "hayir" | "kismi")*: Konuşma anında konuşmacının ekranda görünüp görünmediği (`"kismi"`: segmentin yalnızca bir bölümünde görünüyorsa veya yalnız eli/silueti seçiliyorsa).
- `not` *(str | null)*: Üst üste konuşma, yanlış bölünmüş segment veya Whisper uydurma satırı (`docs/kapi1.md`: ör. `"abone ol"`, `"Altyazı M.K."` gibi halüsinasyonlar burada `"whisper_halusinasyonu"` olarak işaretlenir).

#### Katman B — Boşluk/Sahne Karakter Etiketleme (AD Boşluğu Bazlı, `#33`, `#35`, `#37` AS1)
`data/interim/<klip>.gaps.json` içindeki her boşluk için aşağıdaki alanlar doldurulur:
- `gap_id` *(int)*: `.gaps.json` içindeki boşluk `id`.
- `start`, `end` *(float)*: Klip içi saniye.
- `gorunen_karakterler` *(list[str])*: Boşluk boyunca ekranda görünen tüm karakterlerin kanonik ad veya özel kod listesi (kimse yoksa `[]`).
- `odak_karakterler` *(list[str])*: O boşlukta ana eylemi gerçekleştiren ve AD metninde anılması gereken karakterler (`gorunen_karakterler` alt kümesi; `(boş)` bırakılan boşlukta `[]` olabilir).
- `not` *(str | null)*: Sahne kesimi veya kadro dışı tanım açıklaması.

### 2.4. Kenar Durumları
1. **Arkası dönük / yüzü kapalı kişi:** Kıyafet, fiziksel devamlılık ve hemen önceki/sonraki çekim bağlamından kimliği **kesin** anlaşılıyorsa kanonik ad verilir. Şüphe varsa tahmin yapılmaz; `Belirsiz` yazılır ve `not` alanına kaydedilir.
2. **Hayvan karakterler:** Anlatının yerleşik karakteri olarak `cast.json`'da yer alan hayvanlar kanonik adıyla etiketlenir (ör. `data/cast/sivas/cast.json` içindeki `Sivas` Kangal köpeği). Kadroda olmayan sıradan hayvanlar (ör. `sivas_bzOjtoGhtqM_900` klibindeki avludaki at ve inek) karakter listesine sokulmaz; yalnızca AD metninde nesnel olarak anılır.
3. **Hızlı sahne geçişinde iki çekimin tek boşluğa düşmesi:** Boşluk içindeki her iki çekimde de ekrana giren karakterler `gorunen_karakterler` listesinde birleştirilir; ana eylemi taşıyan karakter(ler) `odak_karakterler` listesine alınır ve `not` alanında `"iki_cekim_tek_bosluk (<kesim_sn>)"` biçiminde belirtilir.

### 2.5. Örnek Dosya Şeması (`data/annotations/<klip>.characters.json`)
Aşağıdaki örnekte `dev` kliplerindeki gerçek yapı gösterilmektedir (`cd_8qpR3Xbqq6A_1416` transkript başlangıcı ve `yerdekiler_huqBz7K8REQ_180` başlangıç boşluğu):

```json
{
  "klip": "cd_8qpR3Xbqq6A_1416",
  "kilavuz_surumu": "v1.0",
  "kadro_disi_notlari": {},
  "konusmacilar": [
    {
      "segment_id": 0,
      "start": 0.811,
      "end": 1.611,
      "konusmaci": "Haluk",
      "muhatap": "Duygu",
      "gorunuyor": "evet",
      "not": null
    },
    {
      "segment_id": 2,
      "start": 3.532,
      "end": 4.512,
      "konusmaci": "Emre",
      "muhatap": "Haluk",
      "gorunuyor": "evet",
      "not": null
    }
  ],
  "bosluklar": [
    {
      "gap_id": 0,
      "start": 24.997,
      "end": 26.683,
      "gorunen_karakterler": ["Haluk", "Duygu"],
      "odak_karakterler": ["Haluk", "Duygu"],
      "not": null
    }
  ]
}
```

`.xlsx` çalışma kitabında tutulacaksa aynı alanlar **`Konuşmacılar`** (`Klip`, `Segment`, `Başlangıç (filmde)`, `Bitiş (filmde)`, `Konuşmacı`, `Muhatap`, `Görünüyor`, `Not`) ve **`Boşluk Karakterleri`** (`Klip`, `Boşluk`, `Başlangıç (filmde)`, `Bitiş (filmde)`, `Görünen karakterler`, `Odak karakterler`, `Not`) sekmelerinde saklanır (birden çok ad virgülle ayrılır).

---

## 3. Ses Olayı Etiketleme (`#16` Eşik Doğrulama ve Altyazı Değerlendirmesi)

Bu bölüm `src/tvacc/audio_events.py`, `src/tvacc/subtitles.py` ve `docs/kapi1.md` bulgularıyla uyumludur.

### 3.1. Kapalı 16 Türkçe Etiket Kümesi (`WHITELIST`)
Etiketlemede `src/tvacc/audio_events.py` dosyasındaki **16 Türkçe etiket** birebir (küçük harf ve Türkçe imla ile; ör. `rüzgâr` şapkalı) kullanılır:

| # | Etiket (Birebir) | Ne Zaman Kullanılır? | Karışan Durumlar / Sınır |
|---:|---|---|---|
| 1 | `gülme` | Kahkaha, kıkırdama, belirgin gülüş | Kısa nefes/tebessüm sessizse etiketlenmez; alaycı kısa gülüş `>= 0,5 sn` ise girer. |
| 2 | `ağlama` | Hıçkırık, ağlama, bebek ağlaması | Yalnızca burun çekme tek seferlikse sınırda kalır; sürekli iç çekme/ağlama etiketlenir. |
| 3 | `fısıltı` | Kısık, nefesli fısıltılı konuşma | Normal alçak sesli konuşmayla karıştırılmaz; konuşma varsa `konusma_ile_cakisiyor: true`. |
| 4 | `bağırma` | Yüksek sesle seslenme, çığlık, haykırma | Vurgulu ama normal tonlu konuşma değildir; `konusma_ile_cakisiyor` genelde `true`. |
| 5 | `müzik` | Belirgin fon müziği veya sahne içi (diegetic) müzik | Kaynağı belirsiz uzak ortam uğultusu etiketlenmez; başlangıç–bitiş tam aralığıyla verilir. |
| 6 | `kapı` | Kapı açma/kapama, çarpma, kapı tıklatma/vurma | Kısa gıcırtı tek anlık olsa bile anlatısal ise `0,5 sn` pencereyle işaretlenir. |
| 7 | `ayak sesleri` | Belirgin yürüme veya koşma adımları | Arka planda zar zor duyulan belirsiz sürtünme etiketlenmez. |
| 8 | `telefon çalıyor` | Sabit hat veya cep telefonu zil sesi | Kapı zili / okul zili ile karıştırılmaz (`zil`). |
| 9 | `köpek havlıyor` | Havlayan köpek sesi | Hırıltı veya inilti bu kümede yoksa `diger:köpek hırıltısı` ile ayrılır. |
| 10 | `alkış` | Seyirci veya kişi alkışlaması | Tek el çırpma değil, belirgin alkış olayı. |
| 11 | `silah sesi` | Ateşli silah patlaması | Çarpma/kapı veya gök gürültüsüyle karıştırılmaz; anlık olay `0,5 sn` pencereyle girilir. |
| 12 | `araba sesi` | Motor, geçiş, korna veya fren yapan taşıt sesi | Uzaktaki belirsiz şehir uğultusu `dusuk` önemde bile zorunlu değildir; sahneyi etkileyen taşıt sesi girilir. |
| 13 | `rüzgâr` | Belirgin rüzgâr uğultusu/esintisi | Mikrofon hışırtısı veya genel dış ortam dip gürültüsü ile karıştırılmaz. |
| 14 | `yağmur` | Belirgin yağmur yağışı/şırıltısı | Akan musluk/duş sesi değil, açıkça yağmur. |
| 15 | `zil` | Kapı zili, okul zili, çan veya uyarı zili | Telefon zil sesi `telefon çalıyor` etiketini alır. |
| 16 | `cam kırılıyor` | Cam kırılma, tuzla buz olma sesi | Metal/tabak çarpması değil, cam kırılması. |

### 3.2. Liste Dışı Önemli Sesler (`diger:<kısa_ad>`)
Kapalı 16'lı kümede yer almayan ancak işitme engelli altyazı izleyicisi (`src/tvacc/subtitles.py`) için hikâye/ortam açısından önemli olan sesler `diger:<kısa_ad>` biçiminde kaydedilir (küçük harf, iki nokta sonrası boşluksuz kısa ad; ör. `diger:köpek hırıltısı`, `diger:televizyon sesi`, `diger:su sesi`).  
`diger:*` kayıtları, `#16` kapsamındaki otomatik AST eşik/F1 doğrulamasında kapalı 16'lı kümeden ayrı tutulur; altyazı kapsama ve eksiklik analizinde ayrıca değerlendirilir.

### 3.3. Zamanlama, Birleştirme ve Çakışma Kuralları
Kurallar `src/tvacc/audio_events.py` (`MIN_EVENT_S = 0.5`, `MAX_GAP_S = 0.5`) ile birebir hizalıdır:
1. **En az `0,5 sn` süre (`MIN_EVENT_S`):** Süresi `0,5 sn` ve üzerindeki olaylar etiketlenir. Tek kapı çarpması veya tek silah sesi gibi anlık ama kritik olaylar, ses anını ortalayacak biçimde en az `0,5 sn` uzunluğunda bir pencereyle (`end - start >= 0.5`) kaydedilir.
2. **Birleştirme eşiği (`MAX_GAP_S = 0.5`):** Aynı etikete sahip ardışık iki ses olayı arasında `<= 0,5 sn` sessizlik varsa ayrı parçalar yerine **tek olay** olarak birleştirilir.
3. **Müzik kuralı:** Belirgin fon müziği veya sahne içi müzik kesintisiz başlangıç–bitiş aralığıyla etiketlenir; belirsiz uzak ortam uğultusu etiketlenmez.
4. **Konuşmayla çakışma (`konusma_ile_cakisiyor`):** Ses olayı bir diyalog segmentiyle zaman bakımından çakışıyorsa (`fısıltı`, `bağırma`, `gülme`, konuşma altındaki `müzik` vb.) `konusma_ile_cakisiyor: true` olarak işaretlenir. Bu bayrak, `docs/kapi1.md` Bulgu 2'de (`yerdekiler_huqBz7K8REQ_180` klibindeki `"Baba!"` kartına `[müzik]` konması) görülen çakışma durumlarını ve `src/tvacc/subtitles.py` içindeki `[etiket]` yerleşimini doğrulamak için zorunludur.

### 3.4. Önem Düzeyi (`onem`)
- **`yuksek`:** Olay örgüsünü değiştirir, karakter tepkisini tetikler veya altyazıda `[etiket]` verilmezse diyalog yanlış anlaşılır (ör. kapı çalmasıyla sahnenin bölünmesi, `bağırma`, önemli `müzik` girişi).
- **`orta`:** Sahne atmosferini veya duygusal tonu belirgin biçimde destekler (ör. belirgin fon müziği, `gülme`, `köpek havlıyor`).
- **`dusuk`:** Ekranda veya arka planda hafif duyulan, altyazıda yer almasa da anlam kaybı yaratmayan sesler (ör. hafif `ayak sesleri`).

### 3.5. Örnek Dosya Şeması (`data/annotations/<klip>.sounds_gold.json`)
Aşağıdaki örnekte `dev` kliplerinin `.sounds.json` çıktılarıyla uyumlu şema gösterilmiştir (`sivas_bzOjtoGhtqM_900`, `cd_8qpR3Xbqq6A_1416`, `yerdekiler_huqBz7K8REQ_180`):

```json
[
  {
    "klip": "yerdekiler_huqBz7K8REQ_180",
    "start": 21.0,
    "end": 24.0,
    "label": "müzik",
    "konusma_ile_cakisiyor": true,
    "onem": "orta",
    "not": "21.33-25.44 konuşma başlangıcıyla çakışan fon müziği"
  },
  {
    "klip": "cd_8qpR3Xbqq6A_1416",
    "start": 68.5,
    "end": 70.0,
    "label": "gülme",
    "konusma_ile_cakisiyor": false,
    "onem": "orta",
    "not": null
  },
  {
    "klip": "sivas_bzOjtoGhtqM_900",
    "start": 99.5,
    "end": 100.5,
    "label": "kapı",
    "konusma_ile_cakisiyor": false,
    "onem": "yuksek",
    "not": null
  }
]
```

`.xlsx` sekmesi kullanılacaksa sütunlar sırasıyla `Klip`, `Başlangıç (sn)`, `Bitiş (sn)`, `Etiket`, `Konuşma ile çakışıyor`, `Önem`, `Not` olur.

---

## 4. Kalite Kontrol, İkinci Etiketleyici (`#21`) ve Veri Paketi Uyumu (`#52`)

### 4.1. Etiketleme Sonrası 6 Maddelik Hızlı Kontrol Listesi
1. **Hece sınırı kontrolü:** Tüm AD metinlerinin ünlü harf sayısı (`count_syllables` kuralı) ilgili satırın `Hece sınırı` değerinden küçük veya eşit mi?
2. **Kanonik ad uyumu:** `cast.json` içindeki tüm adlar büyük/küçük harf ve Türkçe karakterleriyle birebir yazıldı mı; özel kodlar (`KadroDisi_N`, `DisSes`, `Kalabalik`, `Belirsiz`) doğru kullanıldı mı?
3. **Zaman aralığı tutarlılığı:** `.xlsx` satırlarında film saati (`ofset + klip_sn`), JSON dosyalarında klip içi saniye (`0.0` başlangıç) tutarlı mı; ses olaylarında `end - start >= 0.5` ve `start < end` sağlanıyor mu?
4. **`(boş)` gerekçesi:** `(boş)` yazılan AD satırlarında gerçekten yeni görsel eylem/bilgi olmadığı videodan doğrulandı mı?
5. **Ses etiketi ve çakışma bayrağı:** Tüm ses etiketleri 16'lı kapalı kümeden veya `diger:<kısa_ad>` biçiminden mi; konuşma üzerine gelen seslerde `konusma_ile_cakisiyor: true` işaretlendi mi?
6. **`Not` alanları:** Tereddüt edilen, iki çekimin tek boşluğa düştüğü veya kadro dışı kişi açılan her satırda kısa açıklama var mı?

### 4.2. İkinci Etiketleyici (`#21`) ve Uyuşma Kuralları
- **Bağımsızlık (`docs/puanlayici2/mesaj4_referans.md`):** İkinci etiketleyici, birinci etiketleyicinin metinlerini, karakter kararlarını veya ses etiketlerini görmeden kendi dosyası üzerinde bağımsız çalışır.
- **İnsan–insan tavanı (`#21`):**
  - Referans AD metinleri arasında ölçülen anlamsal/SRL benzerlik skoru, otomatik sistemlerin ulaşabileceği **insan–insan tavanını** verir.
  - Karakter ve ses olayı etiketlerinde etiketleyiciler arası uyuşma (oran/Kappa veya olay F1 örtüşmesi) raporlanır.
- **Çelişki kuralı:** İki etiketleyici arasında görüş ayrılığı olduğunda (ör. bir boşluğun `(boş)` bırakılıp bırakılmaması veya sınırda ses olayı) `docs/s3_puanlama_rubrigi.md` Bölüm 8 ile uyumlu biçimde **birincil etiketleyici (proje sorumlusu)** altın kümede önceliklidir; ikinci etiketleyicinin çıktısı insan–insan tavanı ve uyuşma analizi için korunur, sistematik farklar gerekçesiyle `Not` alanında belgelenir.

### 4.3. `#52` Veri Seti Paketleme Uyumu
Telif hakları nedeniyle ham video dosyaları (`.mp4`) kamuya açık veri paketine dahil edilmez. `#52` kapsamında paylaşılacak veri paketi yalnızca şunları içerir:
- Her klip için YouTube video kimliği (`youtube_id`), klip başlangıç ofseti (`ofset_sn`) ve küme bilgisi (`splits.json`),
- Zaman damgalı altın referans dosyaları (`.ref_ad.xlsx` / JSON türevleri, `.characters.json`, `.sounds_gold.json`),
- Yapımlara ait kanonik kadro tanımları (`cast.json`, telifsiz metin alanı).
