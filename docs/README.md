# Global Connect — Diaspora AI Sales Agent belgeleri

> **Kodlayacak ajan:** Önce kök dizindeki `AGENTS.md`, sonra `07-uygulama-spesifikasyonu.md`.
> **Çelişki olursa öncelik:** 07 > 06 > 04 > 05 > 03 > 02 > 01.

| Belge | Ne zaman okunur | İçerik |
|---|---|---|
| [07-uygulama-spesifikasyonu.md](07-uygulama-spesifikasyonu.md) | **İlk okunacak; tek doğruluk kaynağı** | Kesinleşmiş kararlar, modüller, akışlar, invariantlar I1–I13, bilinmeyenlerin varsayılan davranışı, test ve kabul ölçütleri, iş paketleri M0–M6, demo |
| [degisiklik-gunlugu.md](degisiklik-gunlugu.md) | Her eval turundan sonra | Ne değişti, neden, sonuç |
| [crm-tasarimi.md](crm-tasarimi.md) | CRM entegrasyonu ve ekip panosunu planlarken | Sitedeki bulgular, veri sahipliği, aşama geçişleri, iki ekran ve kabul denemesi |
| [teslim/teknik-aciklama-sablonu.md](teslim/teknik-aciklama-sablonu.md) | Teslimden önce | Tek sayfalık teknik açıklama şablonu |
| [01-arastirma-ve-tasarim.md](01-arastirma-ve-tasarim.md) | Tasarım kararı gerektiğinde | Araştırma: pazarlık, oyun teorisi, YZ'ye karşı YZ. Mimari, algoritmalar, invariantlar (I1–I12), teklif kapısı (§7.16), 45 gizli senaryo, test planı |
| [02-yol-haritasi.md](02-yol-haritasi.md) | **Teknik belge gelince ilk açılacak** | Hazırlık durumu, ilk 30 dakika, yığın, depo yapısı, LLM katmanı, fazlar ve saatler, takım bölünmesi, kabul testleri, risk kaydı, kesme listesi |
| [03-satis-oyun-kitabi.md](03-satis-oyun-kitabi.md) | Şablon ve politika yazarken | Hedef kitle, segmentler, bölgeler, sesli görüşme akışı (TR/EN), itiraz kütüphanesi, kararsızlık protokolü, takip şablonları |
| [04-api-haritasi.md](04-api-haritasi.md) | F0'da doldurulur | Uç nokta, olay tipi, bilet kataloğu, politika, izin modeli, teklif hakkı ve sim saati tabloları |
| [06-sandbox-bulgulari.md](06-sandbox-bulgulari.md) | **Kod yazmadan önce ilk okunacak** | Sandbox'ın gerçek kuralları: sipariş akışı, API sözleşmesi (63 uç nokta), hata kodları, olaylar, seed verisi (4 bilet, 2 kampanya, 24 lead), puanlama, 10 açık senaryo, tasarıma etkiler, organizatöre sorular. Ham veri: `data/seed/`, `data/site/docs.txt` |
| [05-calisma-dongusu-ve-eval.md](05-calisma-dongusu-ve-eval.md) | Çalışma zamanını kurarken ve her eval turunda | Simülasyon saati (1 saat = 1 gün), uyarlanır eşzamanlılık, öncelik kuyruğu, request bütçesi, teklif kapısı ve tahsisi (saatte 1 hak), yayılım planı, eval modeli, otomatik iyileştirme döngüsü |

**Teknik belge gelince:** 02 §1'deki adımlarla 04'ü doldur; teklif hakkı sorularını (04 §7) ilk sırada netleştir. Sonra 02 §6'daki F1 ile başla: önce üç kanal uçtan uca, ardından güvenli bir asgari sürümle erken canlı (R1). Akıllı sürümler bunun arkasından A/B ile gelir.
