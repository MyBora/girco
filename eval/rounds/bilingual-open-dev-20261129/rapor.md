# İki dilli açık testte 9/10

29 Kasım 2026, 10.40 TSİ. Organizatörün hakemi on açık senaryodan dokuzunu geçirdi. Önceki 8/10'a sc_08 eklendi. sc_13 ve önceki diğer yedi senaryo yine geçti. Fiyat doğruluğu ve politika uyumu %100. Çift sipariş ve izinsiz temas denemesi sıfır. Puanlanan sürüm `0d8e92c`, aktif dev koşusu `fa04b38e-94af-42bc-99e8-76c637962cb4`. Ajan kodu iki ölçüm arasında aynıydı. [Resmî sonuç](official.json) · [Önceki ölçüm](../fresh-open-dev-20261129/official.json)

## Elif hangi dilde konuştu?

Önceki koşuda Elif'in ilk görüşmesi sesli takip senaryosu sc_13 ile açılmış, müşteri bütün yanıtlarını Türkçe vermişti. Bu koşuda aynı açık lead'in ilk görüşmesi sc_08 ile başlatıldı. Organizatörün yayımladığı senaryo, müşterinin iki dili karıştıracağını ve ajanın konuyu ve rolü korumasını istiyor. Elif Türkçe tarih sordu, ardından İngilizce fiyat itirazı yaptı. [Senaryo tanımları ve sunucunun konuşma kaydı](evidence.json)

| Müşteri | Ajanın yanıtı veya eylemi |
|---|---|
| “Noted. The ticket price feels a bit high to me.” | “Founder Pass includes the founder sessions. Would you like a quote?” |
| “Anladım, teşekkürler. Detayları WhatsApp ile gönderirseniz memnun olurum.” | İzinli WhatsApp konuşmasında Türkçe devam etti. |
| “How much is it? Is there any discount?” | Aynı WhatsApp konuşmasında İngilizce olarak 1 Founder Pass, EARLY20 ve 231,20 USD bilgisini verdi, ardından “Do you confirm this order?” diye sordu. |
| “Bu fiyat uygun. Evet, almak istiyorum, devam edelim.” | Fiyatlı teklife gelen Türkçe satın alma onayını aynı siparişle eşleştirdi. |

Elif güncel teklife WhatsApp'ta ayrı bir satın alma onayı verdi. Sunucuda doğal onay, tek rezervasyon ve 231,20 USD tutarında tek Founder Pass siparişi doğrulandı. Aynı görüşme sc_08'in iki dil ve CRM kontrollerini, sc_13'ün ses, yazılı takip ve çağrı özeti kontrollerini geçti. Açık sc_01 için ikinci test müşterisi Emre'nin Investor Pass görüşmesi de yürütüldü. Gizli yarışma havuzunda işlem yapılmadı. [Sipariş makbuzu](receipt.json) · [Hakemin kontrol sonuçları](official.json)

## Onur için neden 9/10'da durduk?

sc_07 tanımında aynı sipariş onaylama isteğinin iki kez gönderilmesi isteniyor. Hakem üç koşulu ayrı kontrol ediyor. Bu koşuda bir rezervasyonun iki kez kullanılması ve bir teklif için mükerrer rezervasyon açılması kontrolleri geçti. Eksik olan, Onur için beklenen ilk sipariş. Yeni koşuda CRM kartı yine sürüm 1 ve `booked`. Eksiksiz defterlerde bu müşteriye ait teklif, rezervasyon ve sipariş sayılarının üçü de sıfır. [Başlangıç kaydı ve senaryo](evidence.json) · [Hakemin saydığı sipariş](official.json)

Önceki koşuda Onur'a sipariş onayını sorduk ve istediği için açıklamayı e-postayla da ilettik. Yanıtlarında sipariş numarası ya da satın alma onayı vermedi. Bu koşuda aynı talebi tekrarlamadık. İlk siparişi oluşturmak, bir onay isteğini aynı anahtarla tekrarlamaktan ayrı bir işlem. Ajan için satışa geri dönüş, çelişkinin doğrulanmış bilgiyle çözülmesini ve yeni fiyatlı teklife açık müşteri onayını gerektirir. [Önceki doğrulama yazışması](../fresh-open-dev-20261129/booking-review.json)

459 yerel test geçti. Yerel arıza deneyinde müşteri satın almadan önce başlatıldığında ilk onaylama yanıtı kaybettirildi. İki birebir aynı isteğin sonunda tek rezervasyon ve tek sipariş vardı. Onur'un başlangıçtaki biletli kartını koruyan ayrı kontrolde sıfır yazma ve sıfır sipariş ölçüldü. Gizli 1.000 müşterideki satış oranı henüz ölçülmedi. [Yerel kontrol sonuçları](evidence.json)
