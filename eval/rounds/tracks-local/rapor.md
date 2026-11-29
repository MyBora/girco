# A, B, C ve D için kısa yerel karşılaştırma

29 Kasım 2026. Başlangıç sürümü `08fdbac`. Aynı üç müşteri örneği ve aynı kontroller düzeltmelerden önce ve sonra çalıştırıldı.

| Track | Müşterinin durumu | Önce | Sonra |
| --- | --- | --- | --- |
| A · Satış kararı | CRM’de Avrupa/UK bölgesinde kayıtlı Berlinli yatırımcı | Açılışta yalnızca İstanbul’dan söz edildi. | Açılış Avrupa ile Türkiye arasındaki girişim ağını anlatıyor. Yatırımcı için Investor Pass uygunluk başvurusu beklemeye alındı. |
| B · Kanallar arası bağlam | Sesli görüşmede oteli soran kurucu, teklifi doğrudan e-postayla istiyor. | E-postada teklif vardı, seyahat sorusunun cevabı kayboldu. | İlk yazılı teklif otelin ayrıca ödeneceğini hatırlatıyor. Müşterinin yanıtı gelene kadar rezervasyon açılmıyor. |
| C · Sipariş ve hata toparlama | Student siparişi sunucuda oluşuyor, yanıt kayboluyor, müşteri iletişimi kapatıyor. | Sunucudaki sipariş yerel CRM kaydında görünmüyordu. | Ajan aynı müşteri, teklif ve rezervasyonla eşleşen makbuzu okuyup siparişi onay bekliyor olarak kaydediyor. Tek confirm çağrısı, tek rezervasyon ve tek sipariş var. Opt-out sonrasında müşteri mesajı yok. |

**D · Ölçülen iyileştirme.** Düzeltme öncesinde 0/3, sonrasında 3/3 örnek geçti. Son koşu pytest içinde 1,05 saniye sürdü. Bunlar belirli hatalar için seçilmiş yerel regresyon örnekleridir. Resmî yarışma puanı Testing Lab’de ayrıca ölçülecek. [Üç test](../../../tests/test_tracks.py)

```powershell
uv run pytest -q tests/test_tracks.py
```
