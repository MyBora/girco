# Satış ajanı için CRM tasarım önerisi

**28 Kasım 2026 · Founder akışında uygulandı ve mock üzerinde doğrulandı.** Ajan, görüşmede öğrendiği bilgiyi organizatörün CRM’ine yazar. Ekip aynı SQLite kayıtlarından tek bir çalıştırma için iş listesi ve müşteri kartları oluşturabilir. [Çalıştırma](../README.md#ekibin-crm-görünümü)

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
| Ekip panosu | Mevcut SQLite dosyasını salt okunur açar. Tek işlemde alınan görünümü yerel bir HTML dosyası olarak kaydeder. Kaynak, son gözlenen sandbox saati ve henüz eşitlenmemiş kayıt sayısı üstte görünür. |

Önceki sürüm görüşme özetini sipariş kapandıktan sonra yazıyordu. Şimdi görüşme, e-posta talebi, iletilmiş teklif, doğrulanmış sipariş, açık ret ve devir ilgili aşamada kaydediliyor. Durum geçişi ve bekleyen CRM kaydı tek SQLite işleminde saklanıyor. Aktivite yazıldıktan sonra kartın sürümü karşılaştırılıyor. Yeniden başlatma sırasında tamamlanmış siparişin eksik CRM yazısı da işleniyor. [Müşteri akışı](../agent/runtime/actor.py) · [CRM yazıcısı](../agent/runtime/crm.py)

## Hangi olay neyi değiştirmeli?

| Gözlenen olay | Önerilen CRM davranışı |
| --- | --- |
| Görüşme bitti | Bir kez `call_summary` kaydet. Müşterinin belirttiği itirazı ve kararlaştırılan sonraki adımı yaz. Bütçe ve dil ancak yeni bilgi varsa güncellensin. |
| Teklif oluşturuldu, ardından iletildi | `quote_id`, tutar, kampanya ve süreyi sakla. Sesli turda teklif söylenince veya yazılı teklifin teslimi doğrulanınca `proposal_sent` için ilerlemeyi değerlendir. Kuyruktaki mesajı “teslim edildi” göstermemeli. |
| Müşteri açıkça onayladı | Onay cümlesini ilgili kapanış sorusuna ve teklife bağla. Kartta onay, hold ve sunucunun sipariş sonucu ayrı görünmeli. Student veya Investor bileti `pending_approval` ise onay bekleyenler arasında gösterilmeli. |
| Kanal reddi veya insana devir | Kanal reddinde o kanalı hemen yerelde engelle. Devirde sebep, son müşteri sözü, açık soru ve run saatine göre takip zamanı ile tek `follow_up_task` oluştur. Devirden sonra otomatik satış durmalı. |

Yazma yolları `PATCH /leads/{id}` ve `POST /activities`. Doğrulama için `GET /leads/{id}/timeline` kullanılır. Her CRM yazması run, müşteri, kaynak olay ve işlem türüne bağlanmalı. Aynı istek tekrarlandığında aynı idempotency anahtarı kullanılmalı. Aynı olay ikinci özet veya görev oluşturmamalı. Eski sürüm nedeniyle `412` alınırsa kart yeniden okunmalı, ekip üyesinin eklediği not korunmalı ve hâlâ gerekli alanlar güncellenmeli. Bu birleştirme istek gövdesini değiştirirse yeni yazma niyeti ve anahtarı oluşturulmalı.

## İlk sürümün iki ekranı

1. **İş listesi.** İnsana devredilenler ve yanıt bekleyenler üstte. Her satırda müşteri, sonraki adım ve durum var. Üst özet yeni siparişleri, devirleri ve CRM kuyruğundaki kayıt sayısını gösteriyor. İsim, müşteri kodu ve durumla filtrelenebilir.
2. **Müşteri kartı.** Üstte profil, kanal izinleri ve yerel engeller. Ortada üç kanalın tek zaman çizelgesi. Yanında güncel teklif, açık onayın kaynağı ve sipariş sonucu. Kaynak etiketleri müşterinin söylediği bilgi, platform hesabı ve ajanın önerisini ayırt etmeli.

## Sunum ve ekip görünümü için alınan kararlar

Satış takibinde iki soru ayrı yer tutuyor. Jüri, ajanın bir müşteriyi dinlediğini ve hangi sonuca ulaştığını görmek istiyor. Ekibin gündelik sorusu ise hangi kaydın takip gerektirdiği. İki görünüm aynı çalıştırmanın aynı SQLite anlık görüntüsünü okuyor.

| Birincil kaynakta öne çıkan fikir | Bilet satışına uygulaması |
| --- | --- |
| Eric Migicovsky, müşterinin geçmişte yaşadığı somut örneği ve ne yaptığını sormayı öneriyor. [YC Startup School](https://www.ycombinator.com/blog/startup-school-week-1-recap-kevin-hale-and-eric-migicovsky/) | Sunumda aynı görüşmedeki soru, gönderilmiş yanıt ve müşterinin hemen sonraki sözü yan yana. Pilot örneği atama sırasındaki ilk tam kayıttan gelir. Seçimde müşterinin olumlu cevap vermesi aranmaz. |
| Leadfeeder’dan Carol Luong, B2B görüşmesinde alıcının önceliklerini ve satın alma zamanını anlamayı, indirimden önce itirazın kaynağını dinlemeyi öneriyor. [YC’de yayımlanan satış rehberi](https://www.ycombinator.com/blog/sales-advice-for-technical-founders/) | Ekip listedeki sonraki adımı, kartta ise itirazı ve eldeki görüşme kaydını görür. Örneğin otel bütçesi sorusunun ardından teklif isteyen kişinin kullandığı kanal talebi de görünür. |
| Salesforce, aşama tanımlarken bir sonraki aşamaya geçmek için hangi koşulun gerçekleşmesi gerektiğini soruyor. [Salesforce Trailhead](https://trailhead.salesforce.com/content/learn/projects/create-an-opportunity-record-type-for-npsp/create-and-manage-stages-and-sales-processes) | Yeni doğrulanan sipariş, yanıt veya onay bekleyen müşteri ve ekibe devredilen iş ayrı sayılır. Önceden biletli müşteri ekip listesinde kendi durumuyla yer alır. |
| HubSpot, kayıt kartlarında etkinlikleri kısa gösterebiliyor ve sayılardan ilgili etkinliklerin ayrıntısına inmeye izin veriyor. [HubSpot CRM kayıt kartları](https://knowledge.hubspot.com/records/use-cards-on-records) | Özetteki sayaç ilgili müşterilere filtre uygular. Müşteri kartında en yeni temas üstte yer alır. Sunumdaki görüşmeden aynı kayda doğrudan geçilir. |

Standart yanıt ile otel örneği aynı tabloda karşılaştırılır. Tablo her grup için açık teklif talebini yanıt sayısıyla birlikte, ayrıca olumsuz veya eksik gözlemleri gösterir. Tamamlanan çift sayısı karar için gereken sekiz çiftle birlikte yazılır. Bunlar pilotun ölçümleridir. Satış sayacı kendi sipariş kaynağını kullanır.

HubSpot'un tarih temelli görev görünümlerinden devir takibini uyarladık. Ekip listesindeki açık devirler kayıtlı takip zamanına göre sıralanır. Süresi geçen devir, ilgili çalıştırmanın son gözlenen saatine göre işaretlenir. Takip zamanı kayıtta yoksa panel tarih üretmez. [HubSpot görev görünümleri](https://knowledge.hubspot.com/tasks/filter-tasks-and-manage-task-views)

## Final öncesi açık noktalar

- Çalıştırıcı şu anda dev türünü ve Founder satışını destekliyor. Final için önce diğer biletlerin uygunluk ve onay akışları, ardından dev yardımcıları kapalı bir değerlendirme çalıştırması gerekiyor.
- Ekipte bir kişi aynı çalıştırmanın ajanını yürütmeli. Diğerleri HTML görünümünü paylaşabilir. Farklı makinelerde bağımsız SQLite dosyaları kullanıldığında iş kuyruğu paylaşılmaz.
- İnsan talebini tanıma, açık Türkçe ve İngilizce ifadelere ve CRM’deki `Human handoff:` işaretine dayanıyor. Yetkili dev oturumunda müşterinin kullandığı farklı ifadeler ile gerçek teslim ve onay olayları doğrulanmalı. [Mock denemesi](../eval/rounds/m2-mock/rapor.md)

**Kabul denemesi.** Elif WhatsApp’ta “e-postayla gönder” dediğinde görev e-posta teklifi olmalı ve sipariş sayısı değişmemeli. Elif daha sonra belirli teklifi açıkça onaylar ve sunucu siparişi doğrularsa yeni satış sayısı bir artmalı. Aynı olay yeniden oynatıldığında sayı sabit kalmalı. Gizem’in genel opt-out kaydı satış kuyruğuna girmemeli. Başlangıçta biletli olan Onur yeni satış hanesine yazılmamalı. Önce bu senaryolar yerel mock’ta, dev erişimi açıldığında da organizatörün zaman çizelgesi ve run durumuyla karşılaştırılarak doğrulanmalı.
