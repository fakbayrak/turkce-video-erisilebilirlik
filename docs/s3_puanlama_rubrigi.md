# S3 İnsan Puanlama Rubriği (Türkçe Sesli Betimleme)

Bu belge `data/annotations/s3_puanlama.xlsx` sayfasını puanlarken yanınızda açık tutmanız içindir.

## 1. Ne puanlıyorsunuz?

Her satır, bir diyalog boşluğu için bir sistemin yazdığı betimlemedir. Aynı boşluğun üç sistemi (gizli kod A/B/C) ardışık satırlardadır. Hangi kodun hangi sistem olduğu size gösterilmez. Başlangıç/Bitiş sütunları yalnız videoda yer bulmak içindir (`s3_puanlama.xlsx`'te klip içi saat; `s3_puanlama_faruk.xlsx` ve puanlayıcı 2 dosyalarında filmdeki saat = YouTube zaman çubuğu, 2026-12-17). Sütunlar: Klip, Boşluk, Başlangıç, Bitiş, Betimleme, Kod, Doğruluk, Önem, Anlaşılırlık, En iyi, Not.

## 2. Uygulama adımları

1. Klibi açın (`data/raw/<klip>.mp4`).
2. Satırdaki Başlangıç zamanına gidin, boşluğu (Başlangıç–Bitiş) ve çevresini izleyin.
3. Aynı boşluğun üç satırını okuyun.
4. Her satır için üç boyutu 1–5 tam sayıyla puanlayın; her boyutu ayrı değerlendirin (biri düşük diye hepsini düşürmeyin).
5. Boşluğun ilk satırına "En iyi" olarak A/B/C yazın.

## 3. Boyutlar ve çapalar

2 ve 4 ara durumlardır: iki çapa arasında kalıyorsa ara değeri verin.
Örnekler dev klibi *Sivas* 15:00–18:00'dan (`sivas_bzOjtoGhtqM_900`, puanlanacak kliplerde yok) gerçek sistem çıktılarıdır; köşeli parantez klip içi saniyedir. Örneklerin açıklamaları videoyla doğrulandı (Faruk, 2026-12-16). "Olay" atıfları bu klibin elle yazılmış olay listesine (`data/annotations/sivas_bzOjtoGhtqM_900.events.json`) aittir.

### Doğruluk: söylenen ekranda gerçekten var mı?
- **5:** Her söylenen ekranda var; kişi, eylem, nesne doğru. *"Bıyıklı adam kahverengi bir atın yanından geçiyor."* [105–112] (adam gerçekten bıyıklı ve atın yanından geçiyor)
- **3:** Çoğu doğru, bir parça yanlış ya da kesin olmayan tahmin. *"Sakallı adam pencereden dışarı bakıp çocuğa yöneliyor."* [4–9] (ana eylem doğru: adam çocuğa bakıp yöneliyor; ama pencereden değil avludan bakıyor ve sakallı değil bıyıklı)
- **4 (ara durum örneği):** *"Adam yıkık duvarların arasında yürüyor."* [89–105] (adam yürüyor, ama duvarlar yıkık değil, yalnız dış cephe hasarlı: küçük bir ayrıntı abartılmış)
- **1:** Ana içerik uydurma ya da yanlış kişi/eylem. *"Çocuk arabaya biniyor."* (uydurma örnek: sahnede çocuk yok, kadın yürüyor; incelenen sistem çıktılarında doğrulanmış bir 1 örneği seçilmedi)

### Önem: o anda anlatılması gereken en önemli görsel bilgi seçilmiş mi?
- **5:** Hikâyeyi ya da anlamı belirleyen olay anlatılmış. *"Bıyıklı adam ceketini asıyor."* [145–168] (eve dönen adamın yerleşmesi, 166–170. sn; olay E10)
- **3:** Sahneyle ilgili ama ikincil bir bilgi; asıl olay anlatılmamış ya da yalnız kısmen. *"Bıyıklı adam kahverengi bir atın yanından geçiyor."* [105–112] (doğru, ama adamın geçerken ata eliyle hafifçe vurması, yani ata yakınlığı söylenmemiş; olay E4)
- **1:** Önemsiz ayrıntı; asıl olay kaçmış. *"İnek yeri eşeliyor, at başı eğik."* [144–168] (inek ve at gerçekten görünüyor, ama aynı aralıktaki asıl olaylar söylenmemiş: küçük çocuk bahçeden bir şey alıyor, adam ceketini asıyor)

Aynı cümle bir boyutta 5, diğerinde 3 olabilir (yukarıdaki at cümlesi gibi): boyutlar birbirinden bağımsızdır.

### Anlaşılırlık: görmeyen dinleyici kimin ne yaptığını anlıyor mu?
- **5:** Özne ve eylem açık, Türkçe doğal, tek dinlemede anlaşılır. *"Bıyıklı adam içeri giriyor, at dışarıda bekliyor."* [125–132]
- **3:** Anlaşılır ama özne belirsiz, cümle ağır ya da biraz yapay. *"Karanlıkta sobada ateş yakan el seçilir."* [132–138] (kimin eli belirsiz, "seçilir" yapay)
- **1:** Kimin ne yaptığı anlaşılmıyor; bozuk ya da çevrilmiş gibi Türkçe. *"O ona onu verdiği şeyle orada olan."* (uydurma örnek: sistemlerde bu düzeyde bozuk cümle görülmedi)

Zamanlama (olayla eşzamanlılık) insan puanlamasında yoktur: sayfa yalnız boşluğu gösterdiği için ön denemede her satıra 5 verildi, sistemleri ayırmadı (2026-12-17). Zamanlama otomatik ölçülür.

## 4. "(boş)" satırı

Sistem o boşluğa bir şey yazmamışsa:
- Boşlukta anlatılacak önemli bir şey yoksa: **Önem 5**, diğer boyutlar boş.
- Önemli bir olay kaçırılmışsa: **Önem 1**, diğer boyutlar boş.

## 5. "En iyi"

Boşluk başına bir kez, o boşluğun **ilk satırına** A/B/C yazın. Eşitlikte en iyilerden birini seçip Not'a "eşit" yazın.

## 6. Sık karşılaşılan durumlar

- **Kısmen doğru cümle:** Doğruluk'u düşürün (genelde 2–3); Önem'i yalnız doğru aktarılan kısma göre verin.
- **Tamamen yanlış cümle (Doğruluk 1):** Önem 1. Dinleyiciye doğru bilgi ulaşmıyor, hedeflenen olay önemli olsa bile (2026-12-17).
- **Anlaşılırlık yalnız dil ve açıklıktır:** doğruluk ve önemden bağımsız. Örn. ekranda köpek varken *"Çocuklar koyunu tutuyor."* → Doğruluk 1, Önem 1, Anlaşılırlık 5 (2026-12-17).
- **Doğru ama önemsiz:** Doğruluk 5 olabilir; Önem düşük (1–2) verilir.
- **Kişi adı yerine "adam", "kadın" demek hata değildir:** Karakter adlandırma henüz sistemde yok. Dinleyici için kimin kim olduğu belirsiz kalıyorsa bunu yalnız Anlaşılırlık'ta değerlendirin.
- **Okunma süresine sığmıyor gibi görünse de** metni değerlendirin; sığma/süre ve zamanlama bu puanlamanın konusu değil (otomatik ölçülür).
- Kararsızsanız Not sütununa kısa bir gerekçe yazın.

- **Boşluğa betimleme gerekmiyorsa** (anlatılacak önemli görsel bir şey yok) ama sistem bir şey yazmışsa: **Önem en fazla 2** (cümle doğru ve açık olsa bile). Doğruluk ve Anlaşılırlık yine ayrıca puanlanır.
- **"En iyi" hücresine yalnız A/B/C yazın**; gerekçe ya da yorum Not sütununa. Hepsi kötüyse en az kötüsünü seçin.

## 7. Ön deneme

İki puanlayıcı önce aynı 20 satırı birbirinden bağımsız puanlar. Uyuşma her boyut için Krippendorff alfa (sıralı) ile ölçülür; alfa 0,67'nin altında kalan boyutların çapaları tartışılıp düzeltilir, sonra asıl puanlamaya geçilir. Uyuşmayı ölçenler insan puanlayıcılardır; LLM hakemi ayrı bir ölçüttür ve bu uyuşmaya dahil değildir.

**Sonuç (2026-12-17, 21 satır):** Doğruluk α=0,67, En iyi α=0,76 (6/7 aynı) geçti; Önem α=0,31, Anlaşılırlık α=−0,01 geçmedi. Neden: yanlış cümlede Önem/Anlaşılırlık yorumu (Puanlayıcı 2 yanlış cümleye her boyutta 1 verdi) ve Önem–Anlaşılırlık ayrılmadı. 6. bölümdeki iki kural eklendi. İkinci ön deneme yapılmadı (Faruk kararı); raporda sınırlılık olarak yazılır. Asıl puanlamadaki ortak 75 satırdan α yeniden hesaplanır.

## 8. Puanlayıcılar ve iş bölümü

- **Puanlayıcı 1 (Faruk):** ön deneme (7 boşluk, 21 satır) + Puanlayıcı 2 ile aynı 25 boşluk (75 satır, `data/annotations/s3_puanlama_faruk.xlsx`). Toplam 96 satır (2026-12-17 kararı; önceki plan 228 satırdı).
- **Puanlayıcı 2 (ikinci insan):** aynı ön deneme + aynı 25 boşluk (75 satır). İnsanlar arası alfa bu ortak satırlardan hesaplanır. **Çelişkide Puanlayıcı 1 önceliklidir:** sonuç tablolarındaki insan puanı Faruk'un puanıdır; Puanlayıcı 2 yalnız uyuşma (alfa) için kullanılır.
- **LLM paneli (3–4 model):** 228 satırın tamamı, aynı rubrikle; insan puanı olmayan 44 boşlukta yalnız LLM puanı vardır (yardımcı sonuç). Video gören model (Gemini, Vertex) ile kare gören modeller (Qwen-VL, GLM-4.6V) ve Claude. Panel insan puanlayıcı sayılmaz: panelin insanlarla uyuşması raporda ayrı bir bulgudur ve #29'daki LLM-hakem metriğine girer. Not: Gemini S2'nin yazar modelidir; panel sonuçları Gemini'li ve Gemini'siz ayrıca raporlanır.
