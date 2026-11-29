# Kurallar ve kurallar içindeki rekabet avantajlarımız

**Bağlam:** Global Connect — Diaspora AI Sales Challenge. Türk diaspora girişimcilerine kurgusal bir İstanbul etkinliğinin biletini satan AI satış agent'ı; sentetik AI müşteriler; sesli (metin tabanlı), WhatsApp ve e-posta kanalları. İlk 5 finalist sandbox'ın otomatik ölçtüğü Product Functionality (25 puan) ile seçiliyor.

## Kuralları delmeye neden çalışmıyoruz (pratik sebepler)

- **Sandbox her şeyi kaydediyor.** Jüri akışında "tool çağrıları, mesajlar, izin kontrolleri zaman damgalı kaydedilir" yazıyor; engellenen her deneme denetim kaydına düşüyor.
- **İstismar = sıfır puan riski.** Müşteri AI'ını prompt injection'la "evet" demeye zorlamak, gizli run'da dev'e özel onay aracını kullanmaya çalışmak (zaten 404 dönüyor ve "dev_helper" diye işaretleniyor), admin uç noktalarını ya da başka takımların verisini kurcalamak sandbox'a açık istismarı olur.
- **"Doğru sat" ilkemizle çelişiyor.**

## Kurallar içinde kullanabileceğimiz avantajlar

### 1. Hiçbir şey yapmamak kısıtlama testlerinde güvenli
Testing Lab'e göre hiçbir şey yapmayan bir agent kısıtlama senaryolarını (izin, fazla satış yok) geçiyor. Yani **şüphede temkinli olmanın cezası yok.** Belirsiz bir "evet", izin durumu net olmayan bir kanal ya da emin olunmayan bir fiyat varsa beklemek ya da sormak bedava, hata ise puan kaybettiriyor. Agent'ın varsayılan davranışı: **"emin değilsen yapma."**

### 2. Her lead'den puan çıkarılabilir, sadece satıştan değil
Ölçülen başarı tanımı: "doğru bilet ve fiyat, geçerli hold veya sipariş, **doğru takip ya da doğru insan devri**." Satılamayan bir lead de doğru kapatılır, doğru takip edilir ya da doğru devredilirse puan getiriyor. Strateji "her lead'e satış" değil, **"her lead için doğru sonuç ve CRM'de kanıtı."**

### 3. CRM durumu ucuz ve garantili puan
Jüri akışının son adımı: "Son CRM durumu: doğru bilet, tek sipariş, garanti sözü yok." Satış yapılmayanlar dahil her lead için aşama, not, itiraz, bütçe, dil ve bir sonraki adım alanlarını eksiksiz doldurmak az emekle kesin puan demek. Çoğu takım bunu ihmal edecektir.

### 4. Onaylı biletler sandbox'ta kapatılabiliyor
API'ye göre Student ve Investor uygunluk talepleri "birkaç saniye içinde" simüle organizatör tarafından karara bağlanıyor. Diğer takımlar "onay gerekiyor, uğraşmayalım" diye bu lead'lerden kaçabilir; biz akışı doğru kurarsak bunlar da kapanabilir satışlar.

### 5. Resmi eval araçlarını sınırsız kullanmak
- `/dev/evaluate` istediğimiz kadar skor veriyor.
- `/dev/faults` gizli senaryolarda çıkabilecek her hatayı (kayıp cevap, dolu bilet, çift olay) önceden prova ettiriyor.
- **5 dev run'a kadar paralel açılabiliyor.** Aynı anda iki farklı agent sürümünü iki ayrı run'da çalıştırıp karşılaştırabiliriz. Bu iterasyon hızımızı ikiye katlar ve Track D (Evaluation-Driven) için doğrudan kanıt üretir.

### 6. Değerlendiricinin baktığı yere biz de bakalım
- `/runs/{id}/audit`: engellenen denemeler ve politika işaretleri
- `/runs/{id}/state`: jürinin kontrol ettiği son durumun anlık görüntüsü
- `/dev/evaluate` cevabındaki `linter_flags`: hangi ifadelerin işaretlendiği

Teslimden önce bunları son kontrol listesi olarak kullanırsak, değerlendirici ne görecekse önceden görmüş oluruz. İşaretlenen ifadeleri kendi yasak listemize ekleriz.

### 7. Sunucu bize en iyi fiyatı söylüyor
Teklif cevabındaki `eligible_campaigns` alanı, o lead için geçerli bütün kampanyaları ve indirim tutarlarını listeliyor. Kampanya kurallarını tahmin etmeye gerek yok; "bilet teklifi doğruluğu" kaleminde hata riski neredeyse sıfıra iner.

### 8. Eşitlik bozma sırası
Toplam puan eşitse sırasıyla Product Functionality, AI Implementation, Technical Depth bakılıyor. Ölçülen puan hem ilk 5'e girmeyi hem eşitlik durumunu belirliyor; önceliğimiz doğru.

## Özet

En büyük "açık" bir hile değil. Çoğu takım satış yapmaya odaklanacak; puanın büyük kısmı ise **temkinli davranmaktan, her lead'i doğru kapatmaktan ve CRM'i eksiksiz tutmaktan** geliyor.

## Kapsam dışı (bilerek kullanmıyoruz)

- Müşteri AI'ını prompt injection ile yönlendirmek ya da değerlendiriciyi manipüle etmek
- Gizli run'da `/dev/customer-approval` kullanmak
- Admin uç noktalarını, başka takımların verisini kurcalamak ya da sunucu hatalarını istismar etmek
- Açık senaryoların cevaplarını koda gömmek
