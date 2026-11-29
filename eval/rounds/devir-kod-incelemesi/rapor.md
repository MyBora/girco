# 29 Kasım 2026 · Satış kararlarının kod incelemesi

Karşılaştırma tabanı GitHub’daki `MyBora/girco` deposunun `feat/m2` dalındaki `3b58a64` commit’idir. Bu sürüm kendi 185 standart testini geçiyordu. Aşağıdaki girdiler mevcut Founder yolculuğuna verildi. İşçi, CRM, onay denetimi ve HTTP adaptörü çalıştı. Sunucu yanıtlarını bellek içindeki sandbox üretti. Model algılaması yerel moddaydı.

| Aynı girdi veya sunucu yanıtı | Devir sürümünde | Düzeltmeden sonra |
| --- | --- | --- |
| İlk sesli yanıtta “Beni artık arama.” | Ajan üç sesli tur daha gönderdi. İletişim engeli kaydedilmedi. | Ajan oturumu kapattı. Sonraki sesli tur, mesaj ve sipariş sayısı sıfır. Sesli kanal engeli kaydedildi. |
| “Please do not send me any more emails.” ve “Stop sending me emails.” | İlki izinleri etkilemedi. İkincisi üç kanalı birden kapattı. | İki ifadede de yalnızca e-posta engeli kaydediliyor. |
| “Is there a bus stop near the venue?” | “stop” nedeniyle tüm kanallar kapandı. | Engel oluşmadı. Aynı mesajda ayrıca “Stop contacting me” varsa tüm kanallar kapanıyor. |
| İlk sesli yanıtta “My total budget is USD 150.” | CRM’de önceki 300 USD kaldı. İlerleyen turdaki açık onayla 231,20 USD’lik sipariş oluştu. | CRM 150 USD oldu. Rezervasyon ve sipariş sayısı sıfır. Aralık ve belirsiz binlik yazımları tek tutar olarak alınmıyor. |
| İlk müşteri onayından sonra `GUEST_CONFIRMATION_MISSING`, ardından ikinci açık evet | Aynı eski onay kimliğiyle ikinci kez sipariş istendi. | İlk rezervasyon bırakıldı. İkinci evetten sonra yeni sunucu kanıtı gelene kadar sipariş isteği bekledi. Yeni kanıtla tek sipariş oluştu. Sunucu aynı kimliği yeni evete açıkça bağlarsa bu da geçerli. |

Hedefli 19 kontrol ve 195 standart test geçti. Standart komut `uv run --frozen pytest -q` ile çalıştı. İsteğe bağlı 100 persona kapsam dışındaydı. Organizatör ve OpenAI API’lerine sıfır çağrı yapıldı. Doğal onay için kullanılan olay bir test girdisidir. Gerçek olay adının ve alanlarının doğrulanması sonraki izinli dev yolculuğuna aittir.

Önceki Testing Lab ekranında sc_05 ve sc_06 geçmişti. Diğer sekiz vakada skoru belirleyen mesaj, sesli tur, tamamlanmış oturum, teklif veya sipariş kaydı eksikti. Bu tur yerel davranışı ölçtü. Resmî skorun değişip değişmediği, aynı dev çalıştırmasına ait sunucu kayıtları üzerinden ölçülebilir. [Devirdeki ekran gözlemleri](../../../docs/devir/CHATGPT_DEVIR_2026-11-29.md)
