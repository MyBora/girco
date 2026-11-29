# Charger takımının açık dev testleri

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
