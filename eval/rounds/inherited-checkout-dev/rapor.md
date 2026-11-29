# Önceden rezervasyonu veya siparişi olan müşteri

29 Kasım 2026, uygulama sürümü `52dc571`. Önceki sürüm `fa91d86` yerel veritabanı boşken müşterinin sunucudaki rezervasyonunu atlayıp yeni bir görüşme başlatabiliyordu. Yeni sürüm ilk temastan önce müşterinin işlem geçmişini kontrol ediyor. Aynı müşteriye ait güncel teklif, fiyatlı mesaj, satın alma onayı ve aktif rezervasyon doğrulandığında aynı rezervasyon tamamlanıyor.

| Yerel ölçüm | Sonuç |
|---|---|
| Yeni 26 regresyon | Önceki sürümde 26 başarısız, yeni sürümde 26 başarılı |
| Tüm pytest | 708 geçti |
| Sabit persona paketi | 100/100 |
| Yazılı yolculuklar | 224/224. Beklenen ve gerçekleşen sipariş 32. Fazladan sipariş 0. |
| Açık Lab tekrarı | 10/10. Yerel sc_07 satış deneyi satın alma öncesinden başlıyor. Biletli seed kontrolünde sipariş 0. |

Kayıp confirm yanıtında iki isteğin gövdesi ve idempotency anahtarı aynı kaldı. Bir sipariş oluştu. İzni geri çekme, fikir değiştirme, yanlış fiyat veya konuşma, eksik uygunluk ve süresi dolmuş rezervasyonda yeni sipariş oluşmadı. Kayıtların 200’lük run görünümünden taştığı örnek de geçti. Önceden verilmiş siparişler CRM’de makbuz numarasıyla görüldü. [Tekrarlanabilir testler](../../../tests/test_inherited_checkout.py)

13.02 TSİ’de resmî hakem aktif dev koşusunda **7/10** verdi. Bu koşuda sc_01 için hiç temas yoktu. sc_08 için hakem yalnızca Türkçe buldu. sc_07 için sunucuda sıfır sipariş vardı. Aynı kart `booked` sürüm 1, ilgili teklif, rezervasyon ve zaman çizelgesi boştu. Önceki 9/10 ayrı bir run’a ait. Bu turda canlı müşteri işlemi yapılmadı. Bir dev satışının eski olaylarında açılmış teklif mesajının `read` durumunda olduğunu ve doğal onay olayının `source=message` taşıyıp mesaj kimliğini içermeyebildiğini doğruladık. Böyle bir onay ancak aynı müşterinin tam fiyatlı teklife verdiği açık yanıtı kesintisiz olay sırasıyla izliyorsa kullanılır. [Resmî skor](official.json) · [Önceki koşunun skoru](../sc07-official-recheck-20261129/official.json)
