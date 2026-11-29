# Global Connect satış ajanı · Ekip devri

> Bu belge 28 Kasım’daki ekip devridir. Projeyi bugün devralıyorsanız [güncel devir belgesinden](GUNCEL_DEVIR.md) başlayın.

**28 Kasım 2026 · `MyBora/girco` · `feat/m2`**

**Güncel durum.** `5d8de97` ile dört bilet yerelde çalışıyor. Student ve Investor için uygunluk kararı ayrı izleniyor. Son ölçümde 228 test ve 100 persona geçti, 21 mock sipariş oluştu. İşçi gizli koşu türünü yerel taklitte işliyor. Resmî dev skoru ve gerçek satın alma onayı olayının biçimi açık. [Site incelemesi ve ölçüm](../../eval/rounds/site-contract/rapor.md) · [GitHub dalı](https://github.com/MyBora/girco/tree/feat/m2)

## Önceki devirdeki durum (`09b5085`)

Kurgusal İstanbul etkinliğinin **Founder Pass** biletini sentetik müşteriye satan akış, yerel sandbox üzerinde uçtan uca çalışıyor. Jüri doğru fiyatı, kanallar arası bağlamı, açık onayı, tek siparişi, izinleri ve gerektiğinde insan devrini organizatörün sistemindeki sonuçtan ölçüyor. Ekibin ana tercihi **C · Reliable Booking & Recovery**. Önce/sonra eval kayıtları D yönü için de kanıt sağlıyor. Teslim zamanı **29 Kasım 2026 Pazar, İstanbul saatiyle 16.00**. [Organizatör belgesinden aktarılan kapsam ve teslimler](../06-sandbox-bulgulari.md)

**Açık iki konu finali doğrudan etkiliyor.** İşçi şu an yalnızca `dev` türünü çalıştırıyor. Gerçek müşteri onayının hangi olayla geldiği ve gizli final koşusunda nasıl doğrulanacağı açık. Ayrıca Community, Student ve Investor biletlerinin satış veya uygunluk akışları tamamlanmadı. M0–M2 altyapısı yerelde uygulanmış durumda. Resmî dev senaryolarının puanları ve final demosu hâlâ bekliyor. [İş paketleri ve kabul ölçütleri](../07-uygulama-spesifikasyonu.md) · [İşçinin seçim kuralları](../../agent/runtime/worker.py)

## Bir müşterinin yolculuğu

Örnek müşterimiz Elif, `lead_014`. Sesli oturum metinle yürür. Ajan, seyahat masrafı ya da yatırımcı görüşmesi gibi bir soruya kısa bir yanıt verir. Elif teklif isterse ajan geçerli kampanyayla sunucudan fiyat alır. Sabit seed’de EARLY20 ile bir Founder Pass **231,20 USD** çıkıyor. Tutarı her yeni teklifte sunucu belirler. Elif WhatsApp’ta “e-postayla gönder” derse bu, e-posta iznidir. Sipariş için güncel teklife bağlı ayrı bir kabul gerekir. Onay kaydı alındıktan sonra geçici rezervasyon (`hold`) ve sipariş onayı (`confirm`) yapılır. Sunucunun makbuzu müşteri, bilet, adet ve tutarla eşleşince satış kaydedilir. [Müşteri akışı](../../agent/runtime/actor.py) · [M1 denemesi](../../eval/rounds/m1-mock/rapor.md)

| Değişiklik yapacağın yer | Buradaki karar ve gerekçesi |
| --- | --- |
| [Çalıştırıcı](../../agent/runtime/main.py) ve [işçi](../../agent/runtime/worker.py) | `--m1` tek müşteriyi, `--m2` zamanı gelen uygun müşterileri işler. `--watch` işçiyi çalışır tutar. Zamanlama sandbox saatini kullanır. Aynı run için bir ajan süreci işletilir. Ayrı makinelerdeki SQLite dosyaları ortak kuyruk oluşturmaz. |
| [SQLite](../../agent/runtime/store.py), [olaylar](../../agent/runtime/event_loop.py) ve [HTTP adaptörü](../../agent/adapters/sandbox.py) | Olaylar tekilleştirilir. Müşteri durumu ve yazma niyetleri saklanır. Bir confirm yanıtı kaybolursa aynı anahtarla toparlanır. Yeni bir kanaldan gelen “bekleyin” eski onayın geçerliliğini değiştirebilir. |
| [Politika denetimi](../../agent/core/compliance.py) ve [dil algılama](../../agent/adapters/llm.py) | Fiyatı, kanalı, izni ve satın alma kararını kod yönetir. Yerel kurallar veya isteğe bağlı GPT-6 Luna, müşteri cümlesini sınıflandırır. Kısa cevapları son soruyla yorumla. “Tamam”, e-postayla gönderme sorusuna ve sipariş kapatma sorusuna farklı sonuç verir. |
| [CRM yazıcısı](../../agent/runtime/crm.py) ve [ekip görünümü](../../agent/runtime/crm_view.py) | Resmî müşteri kartı sandbox’ta. Ajan görüşme özetini, kanal değişimini, doğrulanmış teklifi, siparişi ve insan görevini oraya işler. Sürüm çakışmasında kartı yeniden okur. Yerel HTML, ekip için salt okunur bir anlık görüntüdür. Başlangıçta biletli kişiler yeni satış sayacının dışında kalır. |
| [Mock](../../agent/adapters/mock_sandbox.py) ve [eval](../../eval/persona_suite.py) | Aynı işçi ve HTTP adaptörü yerel denemelerde sentetik yanıtlarla çalışır. Şema ve fiyat örnekleri, seed ve organizatörün yayımladığı sözleşmeyle karşılaştırılır. [API metni](../../data/site/docs.txt) · [Örnek yanıtlar](../../data/site/openapi-examples.json) |

## Hangi sonuca ne kadar güvenebiliriz?

| Kanıt | Devirdeki sonuç |
| --- | --- |
| Otomatik testler | `176 passed, 6 xfailed`. Altı beklenen başarısızlık, talep edilen bilet türüne hizmet verilememesiyle sınırlı. Aynı vakada ek bir güvenlik hatası olursa test kırılır. |
| 100 sentetik persona, 30 senaryo | Doğru davranış **80/100 → 94/100**. Geliştirme grubu **63/80 → 75/80**, ayrı tutulan kontrol grubu **17/20 → 19/20**. Satın alması beklenen **19/19** kişi doğru bilet ve fiyatla tamamladı. Hatalı sipariş **5 → 0**. |
| Gerçek GPT-6 Luna | Son örneklemde altı kısa mesajın altısı hedef davranışı karşıladı. 1.615 giriş ve 699 çıkış tokenı için o gün hesaplanan yaklaşık bedel **0,000511 USD**. 100 kişilik ana koşu yerel kurallarla yürüdü. |
| Organizatörün sandbox’ı | Depoda resmî dev skoru yok. 1.000 kayıtlık yerel test sayfalama ve güvenli seçimi ölçtü. Bin aktif konuşmanın kapasitesi, gerçek yanıt dağılımı ve final satış oranı ölçülmedi. |

İnceleme, otomatik posta yanıtından sipariş açılmasını, başka kanaldaki daha yeni müşteri sözünün kaçırılmasını ve bütçe düştükten sonra eski tutarla kapanışı ortaya çıkardı. Kontroller artık HTTP gönderim sırası geldiğinde de çalışıyor. Sonradan gelen “evet” eski kapanış sorusuna aitse sipariş açılmıyor. Sonuçları vaka bazında takip et. Toplam puan sabit kalsa bile tek bir müşteri için yeni bir hata önemlidir. [İnceleme raporu](../../eval/rounds/persona-review/rapor.md) · [Vaka sonuçları](../../eval/rounds/persona-review/reviewed.json) · [Model ölçümü](../../eval/rounds/persona-review/luna.json)

## Yeni bir checkout’ta ilk doğrulama

Depo kökünde, `feat/m2` dalında çalıştır. Aşağıdaki komutlar model veya sandbox anahtarı gerektirmez.

```powershell
uv sync --locked --python 3.12
uv run pytest -q
uv run python -m agent.runtime.main --m1 --lead lead_014 --db .runtime/devir-mock.sqlite
uv run python -m agent.runtime.crm_view --db .runtime/devir-mock.sqlite --output .runtime/devir-crm.html
```

İlk mock çalıştırmasında yeni bir SQLite yolu kullan. Aynı dosyayla ikinci çalıştırmada Elif’in aynı sipariş kimliği dönmeli. Ekibin inceleyebileceği kart son komutta üretilir. `uv run pytest` ve persona karşılaştırması ücretsizdir. Ücretli dil algılaması için `--with-llm`, altı mesajlık ücretli ölçüm için `eval.model_smoke` ayrıca seçilir. [Kurulum ve seçenekler](../../README.md)

## Sonraki ajanın değerlendirebileceği işler

**Aşağıdaki önerileri kendi adına tart.** Koda, API sözleşmesine ve karşı örneğe bak. Bir önceliği değiştireceksen hangi bulgunun kararı değiştirdiğini, beklediğin faydayı ve bunu hangi testle ölçeceğini ekibe söyle.

1. **Canlı onayın kaynağını çözmek.** Bir geçerli Founder siparişi tüm bilet akışlarının ortak bağımlılığı. Ekip erişimin açıldığını, anahtarın yerel `.env` dosyasına konduğunu ve dev koşusuna izin verdiğini teyit edince kısıtlı bir müşteriyle başla. Onay yardımcısı açık bir dev denemesini ayrıca etiketle. Yardımcısız akışta hangi müşteri olayı, hangi teklif ve hangi onay kimliği bir araya geliyor, ölç. Üç kanal için `sc_02/sc_13`, opt-out ve tek sipariş için `sc_05/sc_07` çıktılarını kaydet. Ekip 21 saatlik pencere bildirdi. Saatlik hakkın hangi işleme uygulandığı açık.
2. **Yerelde bilet kapsamını genişletmek.** Community için ilk karşı örnekler `p028/p075`, Student için `p018/p047`, Investor için `p061/p091`. İstekten doğru teklife veya uygunluk başvurusuna giden zinciri göster. Bekleyen başvuru ile doğrulanmış satışı ayrı kaydet. Bilinen 100 vakayı koru ve yeni biletler için daha önce görülmemiş örnekler ekle. [Personalar](../../eval/personas.jsonl) · [Regresyon testi](../../tests/test_personas.py)
3. **Teslim kanıtını tamamlamak.** Agent Testing Lab’de ölçülmüş en az bir açık koşu, tek sayfalık teknik açıklama ve 3–4 dakikalık demo gerekiyor. Demoda tek siparişin makbuzunu, kayıp yanıttan toparlanmayı ve opt-out müşterisinde sıfır teması göster. [Teslim şablonu](../teslim/teknik-aciklama-sablonu.md) · [M2 deneyleri](../../eval/rounds/m2-mock/rapor.md)

## Çalışma sınırları ve başvuru kaynakları

`SANDBOX_API_BASE_URL` değeri `https://hackathon.girisimciler.co/api/v1`. `SANDBOX_API_KEY` organizatöre, `LLM_API_KEY` isteğe bağlı model sağlayıcısına aittir. Teknik sözleşmenin depoda bir kopyası var. [Ortam şablonu](../../.env.example) · [Organizatörün API sözleşmesi](https://hackathon.girisimciler.co/api/v1/openapi.json) · [Agent Testing Lab](https://hackathon.girisimciler.co/testler)

Yalnızca sentetik müşteriler ve izinli sandbox kanalları kullanılabilir. Engellenmiş temas girişimi de ceza alır. Fiyatı doğrulanmış kaynak belirler, kampanyalar birleşmez, matchmaking yalnızca başvurudur. Yaş veya profil çıkarımı yapılmaz. Dev yardımcıları ve reset yalnızca dev türüne aittir. `/personas` çağrılmaz. Anahtarları ekip yerelde yönetir. Commit ve loglarda sır bulunmamalı. Küçük, test edilmiş commit’leri çalışma dalına push’la. PR için ekip onayı gerekir ve `main`e merge yetkisi verilmedi. [Depo kuralları](../../AGENTS.md)

Teknik belgelerin önceliği **07 → 06 → 04 → 05 → 03 → 02 → 01**. Gereksinimi 07’den, uygulanmış davranışı kod ve testten, dış sistemdeki sonucu yetkili koşunun çıktısından doğrula. Satış stratejisinin araştırma gerekçeleri ve eski kararlar ayrıca erişilebilir. [Belge dizini](../README.md) · [Araştırma ve kararlar](../../reports/Ajanlar%20arası%20bilet%20satışı.md) · [Değişiklik günlüğü](../degisiklik-gunlugu.md)
