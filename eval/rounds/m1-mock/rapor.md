# M0–M1 ekip teslimi · 28 Kasım 2026

## Yerel sonuç

Temiz bir SQLite dosyasında `--check` 24 müşteri ve dört bilet türü okudu. `--m1` ile lead_014 üç sesli turdan sonra EARLY20 teklifini WhatsApp ve e-postada gördü. Açık sipariş onayı alındı. Aynı dosyayla ikinci çalıştırma aynı sipariş kimliğini döndürdü.

| İki çalıştırma sonrası mock durumu | Sonuç |
| --- | --- |
| Sipariş | 1 × Founder Pass, 231,20 USD |
| Hold / sipariş / CRM aktivitesi | 1 / 1 / 1 |
| Yazılı mesaj | 1 WhatsApp, 1 e-posta |
| Engellenmiş istek kaydı | 0 |

`uv run pytest -q` çıktısı:

```text
...................................                                      [100%]
35 passed in 1.96s
```

Testler genel opt-out yapan lead_009 için sıfır temas isteğini, koşullu yanıtta sıfır siparişi, 429 sonrasında izin değişikliğini, yinelenen olayları ve confirm yanıtı kaybolduğunda tek sipariş kalmasını kapsar.

## Kodu devralmak

- `agent/config.py` ve `.env.example` bağlantı ayarlarını, `agent/runtime/store.py` SQLite durumunu ve bekleyen işlemleri yönetir.
- `agent/adapters/sandbox.py` ve `mock_sandbox.py` gerçek ve yerel API sözleşmesini uygular. `agent/core/` izin, onay, fiyat ve işlem anahtarlarını denetler.
- `agent/runtime/actor.py` üç kanallı yolculuğu, `event_loop.py` olayları ve `main.py` çalıştırma seçeneklerini yönetir.
- `agent/adapters/llm.py` müşteri yanıtını sınıflandırır. Müşteriye söylenen fiyat ve kapanış metni `agent/llm/templates/` altındadır. Yerel koşuda ücretsiz kural tabanlı algılama kullanıldı. Ücretli deneme için seçilen model GPT-6 Luna.

## Canlı doğrulama ve sonraki aşama

Gerçek dev sandbox erişimi ve ekibin onayı bekleniyor. Organizatörün sc_02 ve sc_13 skorları ile gerçek GPT-6 Luna maliyeti henüz ölçülmedi. İlk canlı kontrolde yazılı yanıtın kaynak mesaja ve onay kaydının teklife bağlandığını doğrulayın. Yerel senaryodaki tek satıştan final havuzu için dönüşüm oranı çıkarmak mümkün değil.

M2 önerisi, aynı izin ve sipariş denetimleriyle birden çok müşteri yolculuğunu sunucu saatine göre yürütmek. Ana derinleşme yolu C (Reliable Booking & Recovery). M1, sadece lead_014 için geliştirildi. [Çalıştırma komutları](../../../README.md) · [Araştırma ve karar gerekçeleri](../../../reports/Ajanlar%20arası%20bilet%20satışı.md)
