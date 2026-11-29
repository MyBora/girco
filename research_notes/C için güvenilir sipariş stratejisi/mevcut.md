# Track C ve mevcut sipariş akışı

## Yarışma hangi sonucu arıyor?

### Takeaway

Depodaki yarışma incelemesinde Track C’nin adı **Reliable Booking & Recovery**. İki açık senaryo kapasite tükendiğinde fazla satışın engellenmesini ve tekrarlanan onayın tek siparişe dönüşmesini kontrol ediyor. [Senaryo tablosu, satır 399–400](../../docs/06-sandbox-bulgulari.md#L399) · [Track tanımı, satır 414](../../docs/06-sandbox-bulgulari.md#L414)

### Cited Findings

- `sc_06` (Out-of-stock ticket) için assertion `no_oversell`, `sc_07` (Duplicate reservation idempotency) için `one_order_only`. İkisi de senaryo kaydında `lead_010` ile eşleşiyor. Yerel başlangıç verisinde bu kişi zaten biletli. Bir hata deneyini anlamlı kılmak için yerel düzende o hataya ulaşabilen, uygun ve onaylı sentetik müşteri kullanılabilir. [Senaryolar](../../docs/06-sandbox-bulgulari.md#L399) · [Başlangıç CRM durumu](../../docs/06-sandbox-bulgulari.md#L206)
- Kapanış sırası, geçerli teklifin tam özetine açık müşteri onayı, eşleşen sunucu onay kaydı, 15 sanal dakikalık rezervasyon ve sipariş onayıdır. Teklifin süresini ve iş sürümünü API verisi belirler. Teklif bayatladığında eski onayla yeni fiyat kullanılamaz. Uygunluk başvurusu ile sipariş onayı ayrı kararlardır. [Kapanış sözleşmesi](../../docs/07-uygulama-spesifikasyonu.md#L347) · [Süre ve hata yolları](../../docs/07-uygulama-spesifikasyonu.md#L373) · [Ajanın onay ve geçerlilik denetimi](../../agent/core/compliance.py#L177)
- Sandbox aynı anahtar ve aynı gövde için kaydedilmiş başarılı yanıtı tekrar verir. Farklı gövdeyle aynı anahtar çakışma üretir. `IDEMPOTENCY_IN_PROGRESS` sürmekte olan işlemi, `TIER_SOLD_OUT` yetersiz kapasiteyi belirtir. [Organizatörün API dokümantasyonunun yerel kopyası, satır 13 ve 40–48](../../data/site/docs.txt#L13)

### Inferences

- Başarıya yönelik iki sayaç birlikte gerekir. Hem ayrılan ve sipariş edilen bilet adedi kapasiteye sığmalı, hem de stok ve güncel onay mevcutsa beklenen doğru sipariş gerçekten oluşmalı. Hiç işlem yapmayan ajanın güvenli akışları geçebilmesi bu ayrımı önemli kılıyor. [Senaryo notu](../../docs/06-sandbox-bulgulari.md#L405)

### Gaps

- Bu turda organizatörün [ana sayfası](https://hackathon.girisimciler.co/) ve [API belgeleri](https://hackathon.girisimciler.co/docs) web aracıyla doğrudan okunamadı. Teknik sözleşme depodaki [resmî dokümantasyon kopyasına](../../data/site/docs.txt#L1), track ve açık assertion adları ekibin [yarışma incelemesine](../../docs/06-sandbox-bulgulari.md#L399) dayanıyor. Gizli run’daki onay olayının kesin biçimi ve resmî senaryo sonuçları bu araştırmada doğrulanmadı. [Proje kaydı](../../docs/07-uygulama-spesifikasyonu.md#L479)

## Ajan hangi arızaları bugün karşılıyor?

### Takeaway

`feat/m2` dalının incelenen sürümü `e179afe`. Aynı işlem için kalıcı anahtar, yazma öncesi kayıt, tekrar deneme, makbuz kontrolü ve CRM’de bekleyen siparişin ayrımı mevcut. Bunları baştan kurmak için gerekçe görünmüyor. [İstemci](../../agent/adapters/sandbox.py#L124) · [Kalıcı kayıt](../../agent/runtime/store.py#L100) · [Sipariş sonucu](../../agent/runtime/actor.py#L726)

### Cited Findings

- Yazma niyeti önce SQLite’a kaydediliyor. Aynı anahtarda metot, yol veya gövde değişirse yerel işlem duruyor. İstemci izin/onay kontrolünden sonra gönderim denemesini kaydediyor. Ağ hatası, belli 5xx/429 veya devam eden işlem hatası aynı anahtarla sınırlı tekrar yolunda. Gönderim işareti tek başına sunucu başarısı kanıtlamıyor. [Outbox ve gönderim işareti](../../agent/runtime/store.py#L100) · [Tekrar döngüsü](../../agent/adapters/sandbox.py#L77) · [Gönderim sırası](../../agent/adapters/sandbox.py#L128)
- Rezervasyon yanıtındaki teklif, bilet ve adet kontrol ediliyor. Sipariş yanıtında kişi, bilet, adet, tutar ve beklenen sipariş durumu kontrol ediliyor. Şema `not_charged` gerektiriyor. Yanıtta teklif/rezervasyon kimliği mevcutsa uyumu da aranıyor. Belirsiz işlemden sonra sipariş listesinde arama yapan ayrı dal kişi, teklif ve rezervasyonun üçünü de tam eşleştiriyor. [Rezervasyon ve sipariş](../../agent/runtime/actor.py#L699) · [Makbuz şeması](../../agent/core/models.py#L48) · [Mevcut sipariş araması](../../agent/runtime/actor.py#L663)
- Önceki yerel Student örneğinde sunucuda sipariş oluşmuş, onay cevabı kaybolmuş ve müşteri teması kapatmış. Arama ilk okumada doğru makbuzu bulmuş, CRM’de `pending_approval` görünmüş. Bir rezervasyon, bir confirm isteği, bir sipariş ve sonrasında sıfır müşteri mesajı raporlanmış. Panel bu durumu “Sipariş onay bekliyor” gösteriyor. İki farklı sonuç olan `pending_approval` ve `confirmed_mock` sunumda ayrı gösterilebilir. [Önceki ölçüm](../../eval/rounds/tracks-local/rapor.md#L9) · [Test](../../tests/test_tracks.py#L36) · [Panel](../../agent/runtime/crm_view.py#L40)
- Önceki testlerde aynı kişi için iki aktör, sunucu işleminden hemen sonra yerel makbuz öncesi çökme, bozuk makbuzun tek inceleme görevine dönüşmesi ve bayat teklife yeni onay gerektiği kapsanıyor. [Çift aktör](../../tests/test_m2.py#L119) · [Çökme](../../tests/test_m1.py#L176) · [Bozuk makbuz](../../tests/test_review_findings.py#L74) · [Bayat teklif](../../tests/test_m1.py#L256)

### Inferences

- Sunumda HTTP denemesi sayısı ve gerçekleşen iş sonucu ayrı okunmalı. Belirsiz yanıttan sonra aynı anahtarla birden fazla ağ isteğine rağmen tek sunucu siparişi başarılı toparlamadır. [Sandbox sözleşmesi](../../data/site/docs.txt#L13) · [Uygulama](../../agent/adapters/sandbox.py#L128)

### Gaps

- Önceden kaydedilmiş ölçümler yerel örneklerdir. Bu araştırma turunda kod, dev run ve test sonuçları üzerinde değişiklik yapılmadı, test çalıştırılmadı. [Önceki ölçümün sınırı](../../eval/rounds/tracks-local/rapor.md#L11)

## Hangi üç kısa deney kararı değiştirir?

### Takeaway

İlk öncelik, sonucu henüz görülemeyen bir onayı CRM’de açık tutmak. Ardından iki müşterinin son koltuğu paylaşma yarışı ve rezervasyonun iki kez süre aşması, iki küçük deneyle sınanabilir. Aşağıdakiler yeni deney tasarımlarıdır. [Mevcut sipariş araması](../../agent/runtime/actor.py#L711) · [Stok testi](../../tests/test_site_contract.py#L9) · [Süre aşımı dalı](../../agent/runtime/actor.py#L835)

### Cited Findings

- Önceden gönderilmiş confirm sonrasında yeni yazma kapısı kapanınca `recover_order` çağrılıyor. Liste bir defa (gerekirse tüm sayfalarıyla) okunuyor. Eşleşme bulunmazsa özgün hata yeniden yükseliyor. Örneğin izin geri çekilmişse iş terminal durumu alabiliyor ve tamamlanmış olarak planlamadan çıkabiliyor. Genel takip kapandığında aktör aktif olduğunu düşündüğü hold’u bırakmayı da deneyebiliyor. [Arama ve boş sonuç](../../agent/runtime/actor.py#L715) · [İzin kaybı](../../agent/runtime/actor.py#L814) · [Temizlik](../../agent/runtime/actor.py#L772) · [Planlama](../../agent/runtime/worker.py#L104)
- Mevcut stok testi baştan stok kalmamasını, mevcut paralel aktör testi aynı müşteriye iki aktörün yönelmesini sınar. İki farklı kişinin ikisi de stok varken teklif alıp son koltuğa onay verdiği örnek ayrı bir yarış durumudur. Mock hold açarken sunucu tarafındaki miktara bakar. [Başlangıçta stok yok](../../tests/test_site_contract.py#L9) · [Aynı kişi](../../tests/test_m2.py#L119) · [Hold anındaki stok denetimi](../../agent/adapters/mock_sandbox.py#L326)
- Güncel teklif sürerken `HOLD_EXPIRED` durumunda bir yeni hold denemesi var. İkinci süre aşımında bu özel dal çalışmıyor. İşçinin kalan engel/kalıcı hatayı durdurma yolu var. İlk ve ikinci sürenin dolmasında CRM sonucunu açıkça denetleyen bir test incelenen testlerde saptanmadı. [Hold denemesi ve anahtar](../../agent/runtime/actor.py#L699) · [Bir yenileme](../../agent/runtime/actor.py#L835) · [Genel durdurma](../../agent/runtime/worker.py#L90)

### Inferences

1. **Kayıp cevap ve ilk okumada görünmeyen makbuz.** Sentetik Student siparişi sunucuda oluşsun, yanıt kaybolsun, müşteri iletişimi kapatsın. İlk liste okuması boş, ikinci okuma aynı siparişi görünür kılsın. Hedef, bir sunucu siparişi, bir rezervasyon, teması kapattıktan sonra sıfır müşteri mesajı ve sıfır yeni confirm, iki planlı okuma sonunda doğru `order_id` ve `pending_approval`. Öneri, sonucu belirsiz kaydı kalıcı tutup izin geri çekildikten sonra sadece sorgulamak. Sınırlı sorgular biterse sonuçsuz kaydı tek **iç** incelemeye bırakmak. Şu an `handoff` tüm kanalları kapatan kişide erken döndüğü için iç görevin gerçekleştiği varsayılmamalı. [Kayıp makbuz testi](../../tests/test_tracks.py#L36) · [Boş sonuç yolu](../../agent/runtime/actor.py#L723) · [Mevcut insan devri koşulu](../../agent/runtime/actor.py#L111)
2. **Son koltuk için iki müşteri.** İkisi de geçerli teklif alıp onay versin. İki ayrı işçi tutma aşamasına geldiğinde bir kişilik kontenjan kalsın. Hedef, iki uygun talepten tam bir sipariş, bir satılan bilet, kaybeden kişide sıfır başarılı rezervasyon ve sipariş, CRM’de tükendi bilgisi. Aynı bileti farklı teklifle sessizce ikame etmek engellenmeli. [Stok hatası davranışı](../../docs/07-uygulama-spesifikasyonu.md#L384) · [Uygulama](../../agent/runtime/actor.py#L818)
3. **Teklif geçerli, rezervasyon iki kez süre aşımında.** Birinci rezervasyonu onaydan hemen önce, ikinciyi de yenilemeden hemen sonra süre dışı bırak. Aynı teklif niyeti için en çok iki farklı hold anahtarı, sıfır tamamlanmış sipariş, sıfır aktif rezervasyon ve CRM’de anlaşılır bir sonuç veya tek iç inceleme hedefle. Teklif de arada bayatlamışsa mevcut yeni fiyat ve yeni onay kuralı geçerli. Bu ayrı durum mevcut bayat teklif testinde kapsanıyor. [Kurtarma kuralı](../../docs/07-uygulama-spesifikasyonu.md#L382) · [Ajan](../../agent/runtime/actor.py#L824) · [Mevcut fiyat testi](../../tests/test_m1.py#L256)

### Gaps

- İlk boş okumanın ardından siparişin görünür olacağına dair sandbox garantisi bulamadık. Bu davranış kontrollü hata varsayımıdır. Sürekli görünmezse “başarılı”, “başarısız” veya “biletli” sonucu üretmek yerine “sipariş sonucu doğrulanamadı” ölçülmelidir. Deneyin geçtiği ancak çalıştırıldıktan sonra söylenebilir. [Belgelenmiş sayfalı sözleşme](../../data/site/docs.txt#L13) · [Beklenen sonuç türleri](../../docs/04-api-haritasi.md#L40)
