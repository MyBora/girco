# Gizli koşu türü ve Founder onayı

28 Kasım 2026. Başlangıç commit’i `49e8458`, uygulama commit’i `0d90931`. Yerel HTTP simülatörü, SQLite, üç iletişim kanalı ve kural tabanlı dil algılaması kullanıldı.

| Kontrol | Başlangıç | Değişiklik sonrası |
| --- | ---: | ---: |
| Pytest geçen / beklenen başarısız | 176 / 6 | 178 / 6 |
| 100 personada bütün kontrolleri geçen | 94 | 94 |
| Geliştirme / kontrol grubu | 75/80 · 19/20 | 75/80 · 19/20 |
| Beklenen doğru sipariş / istenmeyen sipariş | 19 / 0 | 19 / 0 |

Her iki çalıştırmanın vaka sonuçları kayıtlı `reviewed.json` ile eşleşti. Altı vakadaki tek açık kontrol `requested_tier_served`. Python 3.12 ve `uv.lock` bağımlılıkları kullanıldı. Windows test ortamında TCP loopback kullanılamadığı için asyncio’nun yerel uyandırma mekanizması test sürecinde bir Windows pipe ile çalıştırıldı.

Gizli koşu testinde Founder güncel teklifin siparişini e-postada onayladı. Sunucu onayı eksikken, başka teklife aitken veya müşteri kimlikleri çelişirken rezervasyon ve sipariş sayıları sıfır kaldı. Doğru onay gelince confirm yanıtı kaybedildi. Yeniden deneme ve işçinin yeniden başlatılması sonrasında bir rezervasyon ve bir doğrulanmış sipariş vardı. Test boyunca `/dev/*` çağrısı sıfırdı. Ayrı testte sunucu koşu türünü değiştirince işçi ilk kontrolde durdu.

Testin ürettiği onay olayı örnektir. Organizatörün gerçek olay adı, veri biçimi, teslim sırası ve resmî senaryo skorları ekip izin verdiğinde doğrulanmalıdır. [Testler](../../../tests/test_m2.py) · [100 persona referansı](../persona-review/reviewed.json)
