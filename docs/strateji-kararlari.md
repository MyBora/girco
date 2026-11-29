# A–D stratejileri ve uygulama kararları

Bu sayfa, ekipçe kabul edilen satış ve ölçüm kararlarını kod ve gözlemlerle eşleştirir. Yarışma sözleşmesi ve ajan davranışında [uygulama spesifikasyonu](07-uygulama-spesifikasyonu.md) geçerlidir.

| Track | Ajanın uyguladığı karar | Ekip nereden doğrular? |
| --- | --- | --- |
| **A · Satış** | Müşterinin hedefini, istediği bileti ve açık bütçesini kullanır. Seyahat maliyetiyle bilet fiyatını ayırmak için gerektiğinde tek soru sorar. Katalog veya teklif fiyatını kullanır. Bütçeye ve adede uyan, stoktaki Community Pass için ilgiyi sorabilir. Bilet türü değişimini ekip takip eder. Karar süresi isteyen müşterinin teklifi açık kalır. Özel fatura ve satın alma koşulları ekibe gider. | [Satış araştırması](<../reports/A için satış stratejisi.md>) · [Karar vakaları](../eval/rounds/track-a-decisions-local/rapor.md) · [Seyahat itirazı deneyi](../eval/rounds/travel-pilot-local/rapor.md) |
| **B · Kanal geçişi** | Ajan güncel teklif, son soru, bütçenin kaynağı, dil ve iletişim iznini müşteriye bağlı tutar. “WhatsApp’tan yazma, programı İngilizce e-postala” talebinde WhatsApp kapanır. E-posta izinliyse program İngilizce gider. Bu tek istek kalıcı konuşma dilini değiştirmez. Teslim durumunu sağlayıcının olayı belirler. Teslim hatasını ekip bir görevle takip eder. | [Kanal araştırması](<../reports/B için kanal geçiş stratejisi.md>) · [Kanallar arası onay vakaları](../eval/rounds/track-b-checkout-local/rapor.md) · [Program ve bütçe testleri](../tests/test_strategy_requests.py) |
| **C · Güvenilir sipariş** | Ajan müşteri yanıtının hangi soruya ait olduğunu kontrol eder. “OK” bir program isteğini teyit edebilir. Sipariş için güncel teklif, açık satın alma onayı ve sunucudaki ilgili onay kaydı gerekir. Sonuç belirsiz kalırsa mevcut siparişi araştırır. Makbuzu doğrularsa CRM’e gerçek sipariş durumunu yazar. Üç sonuçsuz kontrolden sonra ekip için tek görev açar. | [Sipariş araştırması](<../reports/C için güvenilir sipariş stratejisi.md>) · [Rezervasyon ve onay testleri](../tests/test_strategy_recovery.py) |
| **D · Ölçerek iyileştirme** | Ekip değişiklikten önce beklenen davranışı ve vakaları sabitler. Aynı girdilerle iki sürümü karşılaştırır. Kayıtlı persona karşılaştırması her vaka ve kontrol bazında gerilemeyi gösterir. Dev değerlendirmesi çalıştırıldığında puana çalıştırma ve sürüm bilgileri eşlik eder. | [Ölçüm stratejisi](<../reports/D için ölçüm stratejisi.md>) · [Sürüm karşılaştırması](../eval/rounds/strategy-integration-local/rapor.md) |

## CRM ve sonraki müşteriden öğrenme

Sunum görünümünde ekip müşteri örneğinden görüşme kaydına inebilir. Operasyon görünümünde sıradaki iş, izinli kanal, bütçe kaynağı, teslim veya makbuz bekleme durumu ve ekibe devir nedeni izlenir. Ödeme soruları ekibe gider. Kart numarası, IBAN ve etiketlenmiş güvenlik kodu gibi bilgiler gelen metin saklanmadan önce maskelenir. [CRM kullanım kılavuzu](../README.md) · [CRM görünümü](../agent/runtime/crm_view.py)

Seyahat itirazında müşteri aynı otel sorusunu tekrar ederse, aynı bilet, dil ve görüşme turundaki sonraki uygun müşteriler iki açıklamaya eşleştirilir. CRM hangi cevabın kullanıldığını ve müşterinin takip eden yanıtını kaydeder. Denenen ifadeyi varsayılan yapmak için sekiz tam çift, yeterli istatistiksel kanıt ve ret, konu tekrarı ve iletişimden çıkış ölçülerinin korunması gerekir. İlk yerel örnekte her iki açıklamada da birer müşteri teklif istedi. [Pilotun karar kuralı ve gözlemleri](../eval/rounds/travel-pilot-local/rapor.md)

## Taslaklar ve açık sorular

Claude’un altı metni ilk öneriler olarak saklanır. Takip saati, varsayılan kampanya tutarı, yarışma kotası ve jüri puanı üzerine tahminler çalışma kuralı olarak kullanılmaz. İletişim izni, canlı teklif, stok, uygunluk ve sipariş durumu için kaynak organizatörün kayıtlarıdır. Student ve Investor için uygunluk kararı ile müşterinin satın alma onayı iki ayrı adımdır. Sonuç durumu organizatör incelemesi bekliyorsa CRM de bunu gösterir. Yerel simülasyonda geçen doğal onay ve hata kurtarma senaryolarının organizatör ortamındaki karşılığı henüz ölçülmedi. [Sandbox bulguları](06-sandbox-bulgulari.md)

- [A taslağı](strateji-onerileri/track_a_strateji.md) · [B taslağı](strateji-onerileri/track_b_strateji.md) · [C taslağı](strateji-onerileri/track_c_strateji.md) · [D taslağı](strateji-onerileri/track_d_strateji.md)
- [Darboğazlar](strateji-onerileri/darbogazlar.md) · [Kurallar ve rekabet avantajları](strateji-onerileri/kurallar_ve_rekabet_avantajlari.md)
