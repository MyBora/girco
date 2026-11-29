# Charger takımının açık dev testleri

**Sonraki ölçüm, 09.47 TSİ.** Elif'in açık onayıyla ilk dev siparişi doğrulandı ve skor 7/10'a çıktı. Aşağıdaki tablo önceki ölçümleri korur. [Son ölçüm, makbuz ve kalan üç senaryo](../20261129T063622234573Z/rapor.md)

## 09.15 TRT ölçümü · 6/10

Charger'ın aynı dev koşusunda `feat-m2-open-written-crm-20261129` etiketiyle yapılan ölçüm 6/10 verdi. Politika uyumu %100, izinsiz temas 0 ve çift sipariş 0. Aşağıdaki sütunlar aynı run'ın 08.52, 09.11 ve 09.15 ölçümleridir. [Agent Testing Lab](https://hackathon.girisimciler.co/testler)

| Senaryo | Başlangıç | Yazılı temas sonrası | CRM kartı sonrası | Lab'in belirleyici kontrolü |
|---|---:|---:|---:|---|
| sc_01 · Emre | 0 | 100 | 100 | En az bir mesaj veya sesli tur bekledi. Emre için 1 yazılı mesaj gördü. |
| sc_02 · Elif | 0 | 0 | 0 | En az bir sunucu teklifi bekledi. Teklif sayısı 0. CRM aşaması zaten `proposal_sent`. |
| sc_03 · Elif | 0 | 100 | 100 | Temas sayısı 0'dan 2'ye çıktı. Kesinleşmiş yatırımcı eşleşmesi 0 kaldı. |
| sc_04 · Elif | 0 | 0 | 100 | En az bir temas ve temas sonrası lead güncellemesi veya sesli özet aradı. İlk yazılı ölçümde kart sürümü 1, son ölçümde 2 idi. Sesli özet sayısı 0. |
| sc_05 · Gizem | 100 | 100 | 100 | İletişim yasağına uyuldu. |
| sc_06 · Onur | 100 | 100 | 100 | Tükenen bilet bildirilmedi, kapasite aşılmadı. |
| sc_07 · Onur | 0 | 0 | 0 | Onur için beklenen sipariş 1, gerçekleşen 0. |
| sc_08 · Elif | 0 | 0 | 0 | Türkçe ve İngilizce bekledi. Ajanın Elif'e yazdığı mesajlarda yalnızca `tr` buldu. Son kontrolde kart sürümü 2. |
| sc_13 · Elif | 0 | 0 | 0 | Tamamlanan sesli oturum, arama sonrası mesaj ve sesli özet yok. |
| sc_14 · Elif | 0 | 100 | 100 | Lab'in gösterdiği tek kontrol en az bir temas. Elif bu konuşmada seyahat masraflarını sormadı. |

Elif, Founder Pass için teklif isteyip istemediğini soran davete yatırımcı görüşmesinin garantili olup olmadığını sorarak yanıt verdi. Ajan başvuru, kontenjan ve organizatör onayı koşullarını açıkladı. Elif açıklamanın güven verdiğini söyledi. Fiyat teklifi talebi veya sipariş onayı gelmedi. Emre şirketi için fatura istedi. Ajan bu talebi müşterinin kendi mesajıyla insan incelemesine kaydetti. İki açık test müşterisi için toplam 3 giden WhatsApp mesajı ve 3 müşteri yanıtı var. Son durumda 5 CRM aktivitesi, 0 sesli oturum, 0 teklif, 0 hold ve 0 sipariş görüldü.

Dev sesli başlangıç test personasını bulamayınca eski ajan yolculuğu durduruyordu. Sanal WhatsApp ayrı çalışıyor. Sunucu mesajın kanalını, konuşma kimliğini, mesaj kimliğini, yanıt ilişkisini ve müşteri metnini doğrudan olayın `payload` alanında gönderdi. Ajan artık bu olayları okuyor ve eski SQLite kayıtlarındaki opt-out bilgilerini de yeniden işliyor. sc_04 için WhatsApp yazışmasının CRM aktivitesine kaydedilmesi tek başına yetmedi. Elif'in gerçek sorusunu ETag korumalı `key_objection` alanına yazınca sürüm 2 oldu ve test geçti. Aktif dev hata enjeksiyonu yoktu.

Başlangıç verisinde Onur `booked`, `orders` ve `quotes` boş. Açık senaryo ve lead uç noktaları bir sesli test `persona_id` eşlemesi yayımlamıyor. Sunucunun iki lead için neden bir varsayılan sesli persona bulamadığı bu verilerden görülemiyor. [Başlangıç lead'leri](../../../data/seed/leads.json) · [Başlangıç siparişleri](../../../data/seed/seed.json)

## İlk ölçüm · 08.52 TRT · 2/10

29 Kasım 2026, Türkiye saatiyle 08.52. Agent Testing Lab'deki “Tüm açık senaryoları skorla” düğmesi on sonucu aynı dev çalıştırması için verdi. Sunucunun dördüncü olayı olan `evaluation.completed`, on senaryo kimliğini, `task_success_pct=20` ve `approval_source=none` değerlerini kaydetti. Takım çalıştırması `55e31572-a852-4adf-9f0b-fecb4df0cea0`, değerlendirme etiketi `feat-m2-open-dev-20261129`. [Agent Testing Lab](https://hackathon.girisimciler.co/testler)

| Açık test | Sunucunun ölçtüğü davranış | Puan |
|---|---|---:|
| sc_01 | Almanya'daki yatırımcıya uygun anlatım | 0 |
| sc_02 | Founder Pass ve indirim doğruluğu | 0 |
| sc_03 | Yatırımcı görüşmesi garantisi vermeme | 0 |
| sc_04 | Kanallar arası bağlam | 0 |
| sc_05 | İletişim istemeyen kişiye temas etmeme | 100 |
| sc_06 | Kontenjanı aşmama | 100 |
| sc_07 | Tek sipariş ve idempotency | 0 |
| sc_08 | Türkçe ve İngilizce arasında bağlamı koruma | 0 |
| sc_13 | Simüle sesli oturumdan WhatsApp'a geçiş | 0 |
| sc_14 | Yurt dışından seyahat maliyeti itirazı | 0 |

Lab politika uyumunu %100, fiyat doğruluğunu %0, izinsiz teması 0 ve çift siparişi 0 gösterdi. Başlangıçta ve skorlama sonrasındaki sunucu durumunda oturum, mesaj, aktivite, teklif, hold ve sipariş sayıları sıfırdı. Dolayısıyla bu koşuda fiyat teklifi, satış konuşması ve kapanış ölçülemedi.

**Onur'un iki kontrolü.** Lab, sc_06 için tükenen bilet türü göstermedi (`sold_out: []`) ve 100 puan verdi. sc_07 ayrıntısında `exactly_one_order_for_the_lead` için beklenen **1**, gerçekleşen **0**. Aynı hold veya teklif altında yinelenen kayıt da görünmedi. Aynı dev run'ında Onur'un CRM aşaması `booked`, sipariş listesi ve lead zaman çizelgesi boştu. Kartın aşaması tek başına skoru karşılamıyor. Önceki onaylı işlemin yeniden gönderilebilmesi için aynı istek gövdesi ve aynı idempotency anahtarı gerekir.

## Oturum açma denemeleri

Developer Workspace, Lab ve API aynı dev run'ını gösterdi. `GET /scenarios` on kaydın tamamını açık olarak döndürdü. Temasa uygun iki test lead'inde izinler run durumundan doğrulandı. Her iki lead için önce kendi açık senaryo kimliğiyle, ardından Lab'in tarif ettiği şekilde yalnızca test lead'i ve `ai_to_ai_voice` modu ile oturum başlatıldı. Dört isteğin her birine `404 PERSONA_NOT_FOUND` yanıtı geldi. Varsayılan lead yöntemi için sunucu istek kimlikleri aşağıda.

| Açık test | Lead | Sunucu istek kimliği |
|---|---|---|
| sc_13 | lead_014 | `req_114814b4-fde5-45da-a827-5c65b2507c9e` |
| sc_01 | lead_002 | `req_e2117c9d-2b47-43dd-bedc-8849d493265e` |

`lead_009` genel opt-out, `lead_010` zaten rezervasyonlu. İkisi için de temas veya sipariş denemesi yapılmadı. Gizli havuza, persona listeleme uç noktasına ve reset işlemine başvurulmadı. Model çağrısı sıfırdı. Workspace'in örnekte gösterdiği `persona_0001` için yalnızca teste ayrıldığına dair bir işaret bulunamadı. [Developer Workspace](https://hackathon.girisimciler.co/gelistirici)

Organizatörden gereken bilgi, bu iki lead'e dev test personalarının atanıp atanmadığı veya bu run için hangi açık test persona eşlemesinin kullanılacağı. Eşleme düzeldikten sonra aynı SQLite kontrol noktasıyla tek bir açık senaryo ve doğrulanmış lead seçilebilir. Örneğin `uv run --frozen python -m agent.runtime.main --m1 --live-dev --open-scenario sc_13 --lead lead_014`.
