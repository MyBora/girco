# Açık Lab, 29 Kasım 2026

10.05 TSİ'de organizatör aynı takım dev koşusunda `a5a6a26` kod sürümünü 7/10 olarak puanladı. Fiyat doğruluğu ve politika uyumu %100. Çift sipariş ve izin ihlali denemesi sıfır. Bu turda açık Lab, Developer Workspace, açık senaryo ayrıntıları, ilgili lead ve sipariş kayıtları okundu. Yeni müşteri teması, sipariş, run değişikliği veya ücretli LLM çağrısı yapılmadı. Sunucu ölçümü mevcut geçmişi değerlendiriyor. [Organizatörün verdiği sonuç](official.json)

| Açık test | Sunucudaki kanıt | İlerlemek için gereken |
|---|---|---|
| sc_07 · tek sipariş | Onur başlangıçtan beri `booked`. Zaman çizelgesi ve sipariş listesi boş. Hakem bu lead için tam bir sipariş arıyor. | Bizim ajanımız I5 nedeniyle ilk satışı başlatmıyor. Güvenli tekrar için ilk onaylı işlem kaydı gerekir. Sunucunun başka bir ajanın ilk siparişini reddedeceği test edilmedi. |
| sc_08 · iki dil | Hakem Elif'in yazışmalarında yalnızca Türkçe görüyor. Elif Türkçe konuştu ve Founder Pass siparişini tamamladı. | Satışa açık test konuşmasında müşterinin iki dilli talebi. Mevcut müşteriye siparişten sonra ek mesaj gönderilmedi. |
| sc_13 · ses ve takip | Dört ses başlangıcında `persona_id` gönderilmedi ve dört yanıt da `404 PERSONA_NOT_FOUND` oldu. Hakem tamamlanmış çağrı, çağrı sonrası takip ve CRM çağrı özeti bulamadı. | Workspace'in **istek örneği** Elif, sc_13 ve `persona_0001` üçlüsünü birlikte veriyor. Bu varyant canlıda ölçülmedi. Örneğin yanıtı temsili. Elif artık satın almış durumda. |

Bu sonuçlar Charger'ın dev koşusuna ait. sc_07 için yinelenen hold ve sipariş kontrolleri geçti; tek eksik Onur'a ait ilk sipariş. sc_13 için API sözleşmesinde yalnızca `lead_id` zorunlu. Agent Testing Lab bu varsayılan çağrıyı tarif ederken Developer Workspace ayrıca persona kimliğini belirten bir örnek veriyor. Diğer takımların istekleri veya senaryo bazında sonuçları bu ekranlarda görünmüyor. [Agent Testing Lab](https://hackathon.girisimciler.co/testler) · [Developer Workspace](https://hackathon.girisimciler.co/gelistirici) · [OpenAPI](https://hackathon.girisimciler.co/api/v1/openapi.json)

## Üretim akışında düzeltilenler

- “İngilizce istemiyorum, Türkçe devam edelim” satış reddi sayılıyordu. Ajan şimdi Türkçe devam ediyor. Müşterinin ayrıca bileti reddettiği ya da teması kestiği birleşik cümlelerde duruyor. Konuşma Türkçeyken İngilizce teklif istendiğinde gerçek teklif kimliği ve fiyatı doğru dilde istenen yazılı kanala gidiyor. E-posta konusu da gövdeyle aynı dilde. Teklif dili yeni teklif turuna veya başka kanala taşınmıyor.
- Mock'ta açık bir teklif isteğini döndüren son turun konuşmacısını `customer` yerine `agent` yaptığımızda eski kod 1 teklif ve sonraki betikli yanıtlarla 1 sipariş üretti. Düzeltilen aktör aynı oturumu bir kez kapattı. Teklif, takip, rezervasyon ve sipariş sayıları sıfırdı. CRM teknik kesintiyi kaydetti. Kaynağı doğrulanmış müşteri yanıtlarıyla satış ve kapanış yolları ayrı testlerde geçiyor.
- Developer Workspace'te yayımlanan `consent.revoked` olayı artık ilgili lead'in yerel izin kaydını güncelliyor. Gönderim sırasını beklerken gelen ses izni iptali isteği HTTP gönderiminden önce durdurdu. Ayrı bir testte fiyat ve müşteri onayından sonra geri çekilen e-posta izni rezervasyonu ve siparişi durdurdu. Testlerde CRM hâlâ izinli görünüyordu. Canlı olay yükünün biçimi henüz gözlenmedi.

## Yerel doğrulama

| Ölçüm | Sonuç |
|---|---|
| pytest | 437 geçti. Ekran görüntülerindeki e-posta iptali, “bus stop”, iki ila dört bilet ve kaynağı belirsiz “I confirm” vakaları dahil. |
| 50 sabit kör karar | Ajan 50/50, kayıtlı bağımsız model 44/50. İlk denemede programın dilini bir sonraki cümlede belirten vaka kaçtı. Düzeltmeden sonra aynı girdilerle tekrar ölçüldü. |
| 100 sentetik persona | 100/100 yerel kabul ölçütü geçti. |
| 1.000 davranış birleşimi | İzin ve bütçesi uygun 60 fiyat talebinin 60'ına teklif ulaştı. İstenmeyen teklif, onaysız rezervasyon/sipariş, izin iptalinden sonra temas ve yankı döngüsünde fazladan tur sıfır. |
| Açık senaryoların yerel betikleri | Mock 10/10. sc_07 betiği Onur'u satış öncesi aşamadan başlatıp ilk onay yanıtını kaybettiriyor. İki aynı istekten tek sipariş ve tek rezervasyon çıkıyor. Ek kontrol Onur'un başlangıçtaki `booked` kaydını koruduğunda aktör sıfır yazma ve sıfır siparişle duruyor. sc_08 betiği dil geçişi istiyor, sc_13'e mock ses personası sağlıyor. |

1.000 birleşim tasarlanmış yerel girdilerdir. Gizli havuzdaki dönüşüm bu çalışmada ölçülmedi. [Yerel sonuçlar, kontrol koşulları ve sabit veri kümesi imzaları](local.json)
