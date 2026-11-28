# Değişiklik Günlüğü (eval turları)

> 05 §7.2 biçiminde, her eval turundan sonra en üste eklenir. Kural ihlali düzeltmeleri önce gelir. Yarışma kuralları asla gevşetilmez.

<!--
## vX.Y — <gerçek saat> / run saati <clock.now>
- Ne:
- Neden: (birincil neden + sıklık; kanıt: lead_id tur/mesaj id)
- Hipotez:
- Dev Lab (/dev/evaluate): önce → sonra (pass, score)
- Simülatör: ihlal, pass^5
- A/B (n = …/…): fark ± güven aralığı
- Karar: korundu / geri alındı
-->

## 28 Kasım 2026 · M0–M1 yerel doğrulama

- Founder yolculuğu üç sesli tur, bir WhatsApp, bir e-posta ve 231,20 USD tutarında tek mock siparişle tamamlandı. Kaynak teklif ve onaylanan adet müşteri kaydına bağlandı.
- Kayıp confirm yanıtı ve yerel kayıt öncesi süreç çökmesi ayrı testlerde denendi. İkisinde de aynı anahtarla devam edilerek tek sipariş doğrulandı. Genel opt-out müşterisi için başlangıç verisi yüklendikten sonra sıfır istek çıktı.
- Koşullu kabul, iletişimi durdurma, yanlış bağlamda evet, bayat teklif, dolu bilet, çift olay, 429 sonrası değişen izin ve reddedilen onay için testler eklendi.
- Ölçüm yerel mock'a aittir. Gerçek model karşılaştırması ve organizatörün sc_02/sc_13 sonuçları bekliyor.
