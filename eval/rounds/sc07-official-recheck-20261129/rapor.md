# sc_07 · Mevcut dev koşusunda 9/10 sonucunun doğrulanması

29 Kasım 2026 saat **12.26 TSİ**. Organizatörün hakemi Charger takımının mevcut dev koşusunda 10 açık senaryodan 9’unu geçirdi. Fiyat doğruluğu ve politika uyumu %100, çift sipariş ve izinsiz temas denemesi sıfır. Değerlendirmeye gönderilen Git sürümü `2089491`. Hakem bu run’da daha önce gerçekleşmiş işlemleri puanladı. Bu turdaki tek yazma işlemi resmî değerlendirmeydi. [Hakemin yanıtı](official.json)

## Eksik sipariş hangi kayıtta?

Lab ve senaryo API’si `sc_07` için `lead_010` kimliğini gösteriyor. Bu koşunun sentetik kartında ve Lab ekranında ad **Derya Güler**. Önceki raporlardaki **Onur Ateş**, aynı kimliğin yerel seed’deki adı. Aynı ayrım diğer açık test kartları için de geçerli. Siparişi ararken sunucudaki run ve lead kimliklerini kullandık. [Yerel seed](../../../data/seed/leads.json) · [Agent Testing Lab](https://hackathon.girisimciler.co/testler)

| Kontrol | Bu koşudaki sonuç |
|---|---|
| CRM kartı ve run durumu | `booked`, sürüm 1 |
| Bu lead için teklif, hold ve sipariş | Üçü de 0. Run defterlerinin üçü de eksiksiz döndü ve tüm kayıtların sahibi belirlenebildi. Ayrıca lead’e göre filtrelenmiş sipariş listesi de boştu. |
| Müşteriden satın alma kanıtı | Bu lead için yazılı mesaj, zaman çizelgesi kaydı ve `customer.approval_recorded` olayı 0. Diğer lead’e ait onay bu hesaba katılmadı. |
| Hakemin üç kontrolü | Tek sipariş için beklenen 1, gerçekleşen 0. Aynı hold’un iki kez tüketilmemesi ve teklif başına mükerrer hold olmaması geçti. |

Lab’deki **Skorla** düğmesi takımın mevcut durumunu inceliyor. Yayımlanmış OpenAPI’de yeni run ve reset seed’e dönüyor. Lead güncellemesi aşamayı yalnızca ileri taşıyabiliyor. `orders.confirm.response` arızası geçerli bir sipariş işlendiğinde yanıtı kaybettiriyor. Ne arıza ne de skor düğmesi eksik ilk siparişi sağlıyor. Açık Lab ekranında veya sözleşmede `sc_07` müşterisini satın alma öncesine alan takıma açık bir işlem bulamadık. Takımın aktif koşusu korundu. [Okuma ve yerel deney sonuçları](evidence.json) · [Yayımlanmış OpenAPI](https://hackathon.girisimciler.co/api/v1/openapi.json) · [Önceki koşudaki kayıt doğrulama yazışması](../fresh-open-dev-20261129/booking-review.json)

## Tekrar denemesinin yerel kontrolü

Satın alma öncesinden başlayan mock deneyinde ilk confirm yanıtı kaybettirildi. Ajan iki özdeş istekten sonra tek hold, tek sipariş ve eşleşen makbuz gördü. Aynı lead’i seed’deki biletli durumunda bırakan ayrı kontrolde 0 yazma, 0 sipariş çıktı. Çevrimdışı açık Lab tekrarı **10/10**, tam pytest **682 geçti, 0 başarısız**. [Kontrollerin çıktısı](evidence.json)

## Organizatöre soru taslağı

Charger takımının dev koşusunda (`fa04b38e-94af-42bc-99e8-76c637962cb4`) açık `sc_07` senaryosu `lead_010` için bir sipariş bekliyor. Kart başlangıç sürümünde biletli görünüyor. Teklif, hold ve sipariş defterlerinde bu müşterinin kaydı yok. Tekrarlamamız gereken mevcut bir onaylı işlem varsa nasıl bulabiliriz? Yoksa müşteriyi satın alma öncesinden başlatan desteklenen test kurulumu hangisi? Geçerli bir müşteri onayıyla işlemi yürütüp aynı confirm isteğini iki kez göndererek doğrulamak istiyoruz.
