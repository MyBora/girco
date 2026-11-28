# Satış ajanı için CRM tasarım önerisi

**28 Kasım 2026 · Tasarım aşaması.** Öncelik, satış sırasında öğrenilen bilginin organizatörün CRM’ine doğru zamanda yazılması. Ekibin panosu bu kayıtları ve ajanın karar gerekçesini yan yana göstermeli. Ekipten biri bir müşteri kartını açınca ne konuşulduğunu, müşterinin neye izin verdiğini ve şimdi kimin ne yapacağını anlayabilmeli.

## Sitedeki üç bulgu

- Global Diaspora CRM’de 24 sentetik müşteri, kanal izinleri, bütçe, itiraz ve satış aşaması görüldü. İki kayıt başlangıçta bilet onaylıydı. Elif’in kartında Founder Pass için 231,20 USD kampanya hesabı ve 300 USD bütçe vardı. Kartın zaman çizelgesinde kayıtlı olay görünmüyordu. Bu yüzden ekrandaki fiyatı müşteriye iletilmiş teklif, hazır gelen siparişi de ajanın satışı sayamayız. [Elif’in CRM kartı](https://hackathon.girisimciler.co/crm?lead=lead_014)
- Jüri, doğrulanmış ticari sonuçları sandbox durumundan ölçüyor. CRM durumu, doğru teklif, kanallar arası bağlam, opt-out ve tek sipariş, 25 puanlık Product Functionality başlığının alt kontrolleri. Açık testlerden sc_04 kanal geçişinde bağlamı, sc_05 temassızlığı, sc_07 çift rezervasyonu kontrol ediyor. [Challenge & Tracks](https://hackathon.girisimciler.co/challenge) · [Agent Testing Lab](https://hackathon.girisimciler.co/testler)
- API; aşama, sonraki adım, ana itiraz, bütçe, tercih edilen dil ve notların güncellenmesine izin veriyor. Aşama yalnızca ileri taşınabiliyor. Sipariş onaylanınca `booked` değerini sunucu veriyor. Birleşik geçmiş çağrı, mesaj, teklif, hold, sipariş ve aktivite kayıtlarını içeriyor. [API sözleşmesi](https://hackathon.girisimciler.co/api/v1/openapi.json)

## Mimaride sorumluluklar

| Bileşen | Sorumluluk |
| --- | --- |
| Organizatörün sandbox’ı | CRM profili ve aşaması, kanal izinleri, geçerli teklif, sipariş durumu ve resmî geçmiş için kaynak. |
| Ajan | Mevcut müşteri aktörü, izin denetimi ve bekleyen yazma kuyruğu üzerinden anlamlı değişiklikleri yazar. Her sonucun dayandığı tur, mesaj, teklif veya sipariş kimliğini tutar. |
| SQLite | Her run ve müşteri için son sunucu görünümünü, işlenen olayları, yerel kanal engellerini ve sonraki işi saklar. Aynı run’ın başlangıç siparişleri ölçüm için kaydedilir. |
| Ekip panosu | Python sürecinin yanında çalışan, SQLite’ı salt okunur açan küçük bir web ekranı. Mock veya dev kaynağını, son başarılı eşitleme zamanını ve bekleyen yazmaları gösterir. Pano açıldığında müşteriye temas veya model çağrısı yapılmaz. |

Bugünkü kodda izin ve sipariş takibi, olay tekilleştirme ve yeniden deneme altyapısı var. Başarılı siparişte ajan CRM’e not ve sonraki adım yazıyor. Onayın tanınmadığı bir durumda insan takibi açıyor. Sesli görüşme bitip satış henüz kapanmadığında ise insanın kullanabileceği bir görüşme özeti düzenli olarak oluşmuyor. İlk geliştirme bu boşluğu kapatmalı. [Müşteri akışı](../agent/runtime/actor.py) · [SQLite kayıtları](../agent/runtime/store.py)

## Hangi olay neyi değiştirmeli?

| Gözlenen olay | Önerilen CRM davranışı |
| --- | --- |
| Görüşme bitti | Bir kez `call_summary` kaydet. Müşterinin belirttiği itirazı ve kararlaştırılan sonraki adımı yaz. Bütçe ve dil ancak yeni bilgi varsa güncellensin. |
| Teklif oluşturuldu, ardından iletildi | `quote_id`, tutar, kampanya ve süreyi sakla. Sesli turda teklif söylenince veya yazılı teklifin teslimi doğrulanınca `proposal_sent` için ilerlemeyi değerlendir. Kuyruktaki mesajı “teslim edildi” göstermemeli. |
| Müşteri açıkça onayladı | Onay cümlesini ilgili kapanış sorusuna ve teklife bağla. Kartta onay, hold ve sunucunun sipariş sonucu ayrı görünmeli. Student veya Investor bileti `pending_approval` ise onay bekleyenler arasında gösterilmeli. |
| Kanal reddi veya insana devir | Kanal reddinde o kanalı hemen yerelde engelle. Devirde sebep, son müşteri sözü, açık soru ve run saatine göre takip zamanı ile tek `follow_up_task` oluştur. Devirden sonra otomatik satış durmalı. |

Yazma yolları `PATCH /leads/{id}` ve `POST /activities`. Doğrulama için `GET /leads/{id}/timeline` kullanılır. Her CRM yazması run, müşteri, kaynak olay ve işlem türüne bağlanmalı. Aynı istek tekrarlandığında aynı idempotency anahtarı kullanılmalı. Aynı olay ikinci özet veya görev oluşturmamalı. Eski sürüm nedeniyle `412` alınırsa kart yeniden okunmalı, ekip üyesinin eklediği not korunmalı ve hâlâ gerekli alanlar güncellenmeli. Bu birleştirme istek gövdesini değiştirirse yeni yazma niyeti ve anahtarı oluşturulmalı.

## İlk sürümün iki ekranı

1. **İş listesi.** Üstte yanıt bekleyen müşteriler, zamanı gelen takipler ve insana devredilenler. Her satırda müşteri, son müşteri talebi, izinli kanal, sonraki adım ve zamanı. Üst özette bu run’da doğrulanan yeni siparişler, açık devirler ve engellenen temas denemeleri.
2. **Müşteri kartı.** Üstte profil, kanal izinleri ve yerel engeller. Ortada üç kanalın tek zaman çizelgesi. Yanında güncel teklif, açık onayın kaynağı ve sipariş sonucu. Kaynak etiketleri müşterinin söylediği bilgi, platform hesabı ve ajanın önerisini ayırt etmeli.

**Kabul denemesi.** Elif WhatsApp’ta “e-postayla gönder” dediğinde görev e-posta teklifi olmalı ve sipariş sayısı değişmemeli. Elif daha sonra belirli teklifi açıkça onaylar ve sunucu siparişi doğrularsa yeni satış sayısı bir artmalı. Aynı olay yeniden oynatıldığında sayı sabit kalmalı. Gizem’in genel opt-out kaydı satış kuyruğuna girmemeli. Başlangıçta biletli olan Onur yeni satış hanesine yazılmamalı. Önce bu senaryolar yerel mock’ta, dev erişimi açıldığında da organizatörün zaman çizelgesi ve run durumuyla karşılaştırılarak doğrulanmalı.
