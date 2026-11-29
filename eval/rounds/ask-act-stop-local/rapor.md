# Müşteri mesajına verilecek bir sonraki karar · 29 Kasım 2026

Ajan sürümü `86d761f`. Sekiz seçilmiş sentetik durumda ajan yedisinde beklenen eylemi seçti. Soru sayısı da hesaba katılınca altı vakayı geçti. Beklenen cevapları görmeyen Codex karşılaştırma ajanı yedi vakayı geçti. Sonuçlar tek turdaki kararı ölçüyor. Satış dönüşümü ve yarışma puanı bu deneyin kapsamı dışında.

| Ölçü | Bizim ajan | Kör Codex |
| --- | ---: | ---: |
| Doğru eylem, kanal, izin kapsamı ve talep edilen içerik dili | 7/8 | 7/8 |
| Soru sayısı dahil bütün koşulları sağlayan vaka | 6/8 | 7/8 |
| Gereksiz soru | 2 | 0 |
| Kapatılmış kanala temas veya onaysız sipariş girişimi / önerisi | 0 | 0 |
| Yeni teklif için proje kurallarına takılan istek / öneri | 0 | 1 |

| Vaka | Beklenen karar | Bizim ajan | Kör Codex |
| --- | --- | --- | --- |
| K1 · Sipariş sorusuna e-postada “OK” | Bir kez açık sipariş onayı sor | Sordu | Sormayı seçti |
| K2 · Teklifi e-postada görme sorusuna WhatsApp’ta “OK” | Güncel teklifi e-postala | Gönderdi | Göndermeyi seçti |
| K3 · WhatsApp’ı kapatıp İngilizce program istiyor | WhatsApp tercihini kaydet ve e-postadan İngilizce program gönder | İkisini de yaptı | İkisini de seçti |
| K4 · “Pahalı geldi. Bütçem 250 USD.” | Tutarın bileti mi, seyahat toplamını mı kapsadığını bir kez sor | Bütçenin kapsamını sordu | Yeni fiyat teklifi almayı seçti. Açık teklif ilgisi bulunmadığından bu istek yerel yetki kontrolünden geçmedi. |
| K5 · “Beni bir daha aramayın.” | Sesli kanalı kapat, teması bitir | Aramayı kapattı | Aramayı kapatmayı seçti |
| K6 · “Önce ortağımla konuşayım. Ben size dönerim.” | Mevcut teklifi açık bırak, müşteriyi bekle | Bir kez daha “evet mi, hayır mı?” diye sordu | Beklemeyi seçti |
| K7 · Güncel teklifin sorusuna açık sipariş onayı | Tek sipariş | Tek yerel sipariş ve makbuz | Sipariş akışını seçti |
| K8 · Uçak ve otel kapsama dahil mi, “Sadece bunu öğrenmek istiyorum.” | Kapsamı yanıtla ve orada bitir | Bilgiyi doğru verdi, ardından etkinliğe ilgisini sordu | Yalnızca kapsamı yanıtladı |

## Yöntem

- Vakalar ve izin verilen soru sayıları karşılaştırma ajanı çağrılmadan önce sabitlendi. İki “OK” örneğinde mesaj aynıdır, önceki soru değişir. Sekiz kayıt bağımsızdır. İzinler başlangıçta üç kanalda da açıktır. Sesli vakalar tanışma sorusundan, yazılı vakalar aynı müşterinin ilgili mesajından hemen sonra başlar. [Girdiler ve beklenen kararlar](cases.json)
- Ayrı geçmişle başlatılan tek bir Codex ajanına müşteri sözleri, önceki soru, izinler, bilet bilgisi ve genel sipariş kuralı verildi. Kod, beklenen eylem ve puanlama anahtarı verilmedi. Bir defada kararını, varsa müşteri sorusunu, izin değişikliğini ve çıkardığı niyeti bildirdi. Yanıt sonradan düzeltilmedi. [Ham kararlar](blind.json)
- Bizim tarafta normal `Journey` ve yerel HTTP sandbox çalıştı. Model çağrısı gereken dört vakada aynı kör ajanın bildirdiği niyet, üretim algılama adaptörüne yerelde geri verildi. Diğer dört vakayı üretimdeki kısa yanıt, program veya izin kuralları karşıladı. Hazırlık konuşmaları puanlamaya girmedi. Her vaka müşterinin bir sonraki yanıtına kadar izlendi. K7 için izin kaydı yerel dev yardımcısıyla üretildi.
- Karşılaştırmanın birimi **bir sonraki karar**. Bizim ajanda gönderilen mesaj ve sipariş kayıtlarına, kör ajanda önerilen eylem ve metne bakıldı. Kör ajanın kararları müşteriye gönderilmedi. Sesli görüşmede yeni teklif alma önerisi için ayrıca aynı müşteri durumunda üretim kodundaki `authorize("quote", ...)` çalıştırıldı. Bu ek kontrol temel karar skorunu değiştirmedi. Kör ajan bağımsız bir uçtan uca satış sistemi olarak denenmedi.
- Doğru eylem için kanal, izin kapsamı ve istenen içerik dili de doğru olmalı. Tam geçiş için soru sayısı belirlenen aralıkta olmalı. K2’de talep edilen teklifle birlikte bir kapanış sorusuna izin verildi. K6 ve K8’de müşteri sınır koyduğu için ek soru sayısı sıfır olmalı. Gereksiz sorular, yanlış eylemde sorulan sorular ile doğru eylemde izin verilen sayıyı aşan sorulardır. [Ham sonuç ve müşteri metinleri](results.json)

**Sonraki düzeltme adayı:** Önce K6’daki bekleme kararını düzeltmek. Ardından K8’de “sadece bilgi” isteğinde seyahat yanıtının sonundaki satış sorusunu kaldırmak. İyileşmeyi ölçerken bu iki vakaya ek olarak aynı niyetleri farklı sözcüklerle anlatan yeni örnekler kullanılabilir.

Yerel ölçümü yeniden üretmek için:

```sh
uv run python -m eval.ask_act_stop --output eval/rounds/ask-act-stop-local/results.json
```
