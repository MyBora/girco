# A–D track’lerinde neye yoğunlaştık?

29 Kasım 2026 · Global Connect · Charger

**Ana track C, güvenilir rezervasyon ve sipariş.** Müşterinin gördüğü fiyatı, açık satın alma yanıtını, sunucu onayını, rezervasyonu ve makbuzu birbirine bağlıyoruz. **D**, bu kararların iyileştiğini aynı girdilerle önce ve sonra ölçüyor. **B** müşteri kanal veya dil değiştirdiğinde bağlamı taşıyor. **A** müşterinin hedefine, bütçesine ve talebine göre sonraki hamleyi seçiyor. [Strateji kararları](strateji-kararlari.md)

| Track | Ürün kararı | Ölçtüğümüz sonuç |
|---|---|---|
| A · Satış kararı | Eksik bilgi eylemi değiştirecekse sor. Açık fiyat isteğini yanıtla, süre isteyeni bekle. | 50 kör sonraki kararda eski ajan 31/50, düzeltilmiş ajan 50/50, cevap anahtarını görmeyen Codex 44/50. Burada tek bir hamle, izin, kanal ve dil ölçüldü. [Deney](../eval/rounds/blind-50-local/rapor.md) |
| B · Kanallar arası devamlılık | Güncel teklif ve son soruyu müşteriyle ilişkilendir. Gönderim anında kanal iznini kontrol et. | 224 yerel yazılı yolculukta 112 uygun fiyat isteğinin tümü cevaplandı. Beklenen 32 sipariş oluştu, fazladan sipariş sayısı sıfırdı. [Deney](../eval/rounds/outside-lab-local/rapor.md) |
| C · Güvenilir sipariş | Yanıt kaybolduğunda mevcut siparişi araştır. Devralınan rezervasyonu yalnızca aynı müşterinin geçerli teklifi, açık onayı ve sunucu kaydı eşleştiğinde tamamla. | 26 yeni yerel kontrolde 0/26 → 26/26. Önceden verilmiş sipariş CRM’de makbuzuyla göründü. [Deney](../eval/rounds/inherited-checkout-dev/rapor.md) |
| D · Ölçerek iyileştirme | Geçerli alıcıyı kaçırmayı ve yanlış satış açmayı ayrı say. Aynı müşterileri iki sürüme ver. | Aynı 100 sentetik vakada doğru siparişler 18 → 19, yanlış siparişler 5 → 0. Bilgi isteyen 27 başka yerel müşteride beklenen sonuca ulaşma 2/27 → 27/27. [100 vaka](../eval/rounds/persona-review/rapor.md) · [27 yolculuk](../eval/rounds/event-information-local/rapor.md) |

## 8/10 puanlamayı nasıl etkiler?

Önceki dev koşusunda 9/10 alındı. Sonraki koşu 7/10 ile başladı. İzinli yatırımcı yolculuğuyla sc_01 geçince aynı koşu 29 Kasım saat 13.59 TSİ’de **8/10** oldu. Hakem fiyat doğruluğunu ve politika uyumunu %100, çift sipariş ile izinsiz temas denemesini sıfır olarak kaydetti. Bu 8/10 ölçümünün koşu kimliği `fc3f135c-ffb5-4dbd-8f53-316ba0da26c9` ve işlemlerin depo sürümü `09a7383`. [Önceki 9/10](../eval/rounds/sc07-official-recheck-20261129/official.json) · [Aynı koşunun ilk 7/10 kaydı](../eval/rounds/inherited-checkout-dev/official.json)

- **sc_07** her iki koşuda da açıktı. Hakem bir sipariş bekliyordu. Kart baştan biletliydi ve müşteriyle eşleşen sipariş bulunamadı. [Kayıt incelemesi](../eval/rounds/sc07-official-recheck-20261129/rapor.md)
- **sc_08** iki sonuç arasındaki fark. Önceki görüşmede ajan Türkçe ve İngilizce kullandı. 8/10 alınan görüşmede müşteri İngilizce fiyat sordu, ajan Türkçe yanıtladı. Müşteri teklifi daha sonra onayladı. [Önceki iki dilli yolculuk](../eval/rounds/bilingual-open-dev-20261129/rapor.md)

Yerel açık senaryo tekrarı **10/10** ve kendi başlangıç durumlarını kullanıyor. Açık Lab puanı doğrudan 100 üzerinden jüri notuna çevrilmiyor. Ürün işlevselliği 25 puan ve gizli senaryolardaki sonuçlarla değerlendiriliyor. Yerel 1.000 davranış birleşimi, organizatörün 1.000 ayrı müşterisindeki dönüşümün ölçümü olarak kullanılamaz. [Jüri ölçütleri](06-sandbox-bulgulari.md) · [Yerel tekrarın kapsamı](../eval/rounds/inherited-checkout-dev/rapor.md)
