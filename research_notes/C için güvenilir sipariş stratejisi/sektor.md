# Güvenilir siparişte sektör uygulamaları

## Sipariş cevabı kaybolursa ne biliyoruz?

### Takeaway

Bağlantı koptuğunda sunucu işlemi tamamlamış olabilir. Stripe bu durumda ilk işlemin izini kalıcı olarak koruyor ve sonucu sunucudaki kayıttan araştırıyor. [Stripe, Advanced error handling](https://docs.stripe.com/error-low-level)

### Cited Findings

- Stripe, ağ hatasından sonra aynı işlem için aynı anahtar ve parametrelerin kullanılmasını, süreç yeniden başlayacaksa anahtarın kalıcı saklanmasını tarif ediyor. Bir sunucu hatası üzerine yeni anahtarla yeni iş başlatmadan önce ilgili nesneyi ve olayları kontrol etmeyi öneriyor. [Stripe, Advanced error handling](https://docs.stripe.com/error-low-level)
- AWS, tek başına benzer görünen bir kaynağın farklı bir işlem tarafından oluşturulmuş olabileceğini gösteriyor. İşlemle bağlantılı benzersiz istemci kimliği aynı niyetle yapılan çağrıları ve yaratılan kaynağı ilişkilendirebiliyor. [Malcolm Featonby, Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

### Inferences

- Bilet ajanı için öneri, yanıtsız onay çağrısından sonra aynı çalıştırma içindeki müşteri, teklif ve rezervasyonla eşleşen siparişi aramak. Eşleşen makbuz varsa oradaki durumu CRM’ye işle. İlk okumada bulunamazsa sonucu belirsiz bırak, izin ve sunucunun tekrar koşulları sürdüğü ölçüde aynı işleme devam et. Makbuzdaki onay bekleme durumunu başarı olarak yükseltme. Depodaki Student örneği bu ayrımı yerel olarak gösteriyor. [Yerel Track C örneği](../../eval/rounds/tracks-local/rapor.md)
- Önerilen ölçü, tek sunucu siparişi gerçekten oluşan kayıp-cevap vakalarında CRM’ye doğru durumla yansıyanların adedidir. Demo için “sunucuda 1 sipariş, CRM’de aynı kimlik ve durum, sonradan ek sipariş 0” doğrudan gözlenebilir bir sonuçtur.

### Gaps

- Stripe API v1 ilk 500 cevabını aynı anahtar için saklayabiliyor. Depodaki yarışma sözleşmesi başarılı yanıtların tekrarlandığını ve hataların saklanmadığını belirtiyor. Stripe’ın anahtar saklama süresi veya hata politikası yarışmaya dair kanıt oluşturmaz. [Stripe, Advanced error handling](https://docs.stripe.com/error-low-level) · [Yarışma API haritası](../../docs/04-api-haritasi.md)

## Hangi deneme aynı işlemin devamıdır?

### Takeaway

AWS’nin örneğinde işlem kimliği istemcinin tek bir niyetini temsil eder. Sonradan gelen aynı kimlikli istekte parametreler değiştiyse servis uyumsuzluk bildirir. [AWS, Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

### Cited Findings

- AWS, özdeş parametreli iki çağrının ayrı sipariş niyetlerini temsil edebileceğini örnekliyor. İstemcinin verdiği kimliği ilk parametrelerle birlikte saklamak hem gerçek tekrarı tanımayı hem değişik içerikle tekrar kullanılan kimliği yakalamayı sağlıyor. [AWS, Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
- Stripe aynı anahtar ve farklı parametre birleşimini hata olarak ele alıyor. Parametreleri düzelterek yeni işlem başlatmadan önce ilk işlemin tamamlanmadığını ve hâlen yürütülmediğini doğrulamayı öneriyor. [Stripe, Advanced error handling](https://docs.stripe.com/error-low-level)

### Inferences

- Ajanda aynı onay denemesi süreç yeniden başlasa bile önceki anahtarı ve gövdeyi kullanmalı. İki biletten üç bilete geçiş yeni bir satın alma kararıdır. Önce belirsiz eski siparişi sunucudan araştır. İlk işlem tamamlandıysa müşteriyi ikinci kez kapatma. Tamamlanmadığı doğrulanırsa güncel teklif ve ona bağlı açık onayla ilerle. Bu, mevcut değişen adet kuralını Track C’nin gecikmiş cevap vakasına uygular. [Yarışma spesifikasyonu, §12](../../docs/07-uygulama-spesifikasyonu.md)
- Yerel karşı örnek önerisi, eski iki biletlik isteğin makbuzu gecikirken üç bilet isteğinin ulaşması. Kontrol edilecek çıktılar eski makbuzun eski teklifle eşleşmesi, yeni teklife eski onayın aktarılmaması ve lead başına oluşan sipariş adedidir.

### Gaps

- Anahtarların ne kadar saklanacağı servise ve kaynağın ömrüne bağlıdır. AWS’nin EC2 için kullandığı süre politikası yarışma servisinin davranışını belirlemez. [AWS, Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

## Yinelenen olaylar ve yoğunluk nasıl yönetilir?

### Takeaway

Stripe aynı ödeme için eşzamanlı tetiklenebilen teslimi bir kez gerçekleştirerek durumunu kaydediyor. AWS geçici arızalarda deneme sayısını sınırlamayı ve talepleri zamana yaymayı öneriyor. [Stripe, Fulfill orders](https://docs.stripe.com/checkout/fulfillment.md?ui=full-page) · [Marc Brooker, Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

### Cited Findings

- Stripe’ın örneğinde aynı oturum birden çok kaynaktan aynı anda tetiklenebiliyor. Teslim işlevi sunucudaki oturumu ve ödeme durumunu okuyor, teslimi bir kez yapıyor ve bu durumu kalıcı olarak işliyor. [Stripe, Fulfill orders](https://docs.stripe.com/checkout/fulfillment.md?ui=full-page)
- AWS, çevrim içi hizmette yeniden denemelerin katmanlar arasında çoğalabileceğini anlatıyor. Denemeleri tek noktada yönetmek, sınır koymak, beklemeyi artırmak ve rastlantısal bir gecikme eklemek aşırı yükü büyütme riskini azaltıyor. [AWS, Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

### Inferences

- Yarışma ajanında aynı makbuz iki kez geldiğinde veya yeniden başlayan işçi kaydı tekrar okuduğunda tek sipariş ve tek anlamlı CRM sonucu aranmalı. Tek bir istekle başarılan bir işlem ve güvenli tekrar gerektiren bir işlem ikisi de bu hedefi karşılayabilir. Deneme sayısını ayrıca kaydetmek gereksiz trafik artışını görünür kılar.
- Hata kodu kararı belirlesin. Yarışma sözleşmesinde `IDEMPOTENCY_IN_PROGRESS` için aynı anahtarla bekleme ve tekrar, `IDEMPOTENCY_CONFLICT` için gövde/anahtar uyuşmazlığını inceleme, `TIER_SOLD_OUT` için kesin satış duruşu tanımlı. Yoğunlukta sunucunun `Retry-After` yanıtını uygula. Kısa demoda zaten tükenmiş bilet için açılan rezervasyon/sipariş sayısını ve belirsiz işlemin kaç deneme/okumada çözüldüğünü kaydetmek yeterli. [Yarışma API haritası](../../docs/04-api-haritasi.md) · [Sandbox hata sözlüğü](../../docs/06-sandbox-bulgulari.md)

### Gaps

- Yarışma API’si olayları imleçle okumayı tarif ediyor. Stripe’ın webhook ve gerçek ödeme altyapısı kendi ürün sözleşmesine özgü. Buradaki öneri, aynı olay tekrarlandığında aynı iş sonucunu korumaktır. Gerçek işlem sıklığı ve iyileşme süresi için yerel veya resmî koşumdan veri gerekir. [Yarışma API haritası](../../docs/04-api-haritasi.md) · [Stripe, Fulfill orders](https://docs.stripe.com/checkout/fulfillment.md?ui=full-page)
