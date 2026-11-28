# Community Pass yerel ölçümü

28 Kasım 2026. Başlangıç `f5ed2de`, uygulama `1460543`. Her iki ölçüm de yerel HTTP simülatörü ve kural tabanlı algılama kullandı.

| Kontrol | Önce | Sonra |
| --- | ---: | ---: |
| Bütün davranış kontrollerini geçen vaka | 94/100 | 96/100 |
| Geliştirme grubu | 75/80 | 76/80 |
| Ayrı tutulan 20 vaka | 19/20 | 20/20 |
| Pytest geçen / beklenen başarısız | 178 / 6 | 186 / 4 |

Önceki simülatör, CRM'deki bilet tercihi ne olursa olsun müşteri adına “Founder Pass teklifini istiyorum” diyordu. Sentetik müşterinin cümlesi artık kendi kaydındaki bileti adlandırıyor. Bu değişiklik tek başına uygulandığında 100 vaka referansla birebir eşleşti. Senaryo metinleri ve puanlama ölçütleri korundu. Üretim kodu değişince yalnızca p028 ve p075 değişti. Her ikisi de kendi Community teklifini aldı ve ayrı sipariş onayından sonra birer makbuz oluştu. Student ve Investor için dört uygunluk vakası açık.

Bağımsız testte mock fiyat 157 USD olarak değiştirildi. E-posta ve makbuz sunucunun aynı fiyatını taşıdı. Yalnızca programı e-postayla isteyen müşteride rezervasyon ve sipariş sayısı sıfır kaldı. Bilet tercihi rezervasyondan sonra değişince rezervasyon bırakıldı. İşçi yeniden başladığında önceki satış yinelenmedi.

Bu sonuçlar yayınlanmış 100 vakaya aittir. Ekip Community vakalarını geliştirme öncesinde biliyordu. Yeni örneklere genelleme veya canlı dönüşüm ölçülmedi. [Vaka sonuçları](sonuclar.json) · [Önceki referans](../persona-review/reviewed.json)
