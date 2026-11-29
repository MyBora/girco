# Jüri demosu · 3 dk 45 sn

**Sunum:** 29 Kasım 2026 Pazar, 17.30 (ilk beş takım). **Kişi:** bir konuşmacı, bir operatör (klavye). **Ekran:** Command Center panosu, tam ekran. [Pano kurulumu](../../dashboard/README.md)

Jüri Presentation puanında (5) **gerçek API çağrıları ve sandbox durumu** üzerinden canlı demo istiyor. Hazır video ya da yalnızca arayüz yetmez. Demo bu yüzden canlı bir satışla açılır ve her rakamın kaynağı ekranda görünür. [Puanlama](../06-sandbox-bulgulari.md)

## 1. Hangi kipte sunacağız?

| Kip | Ne zaman | Risk |
| --- | --- | --- |
| **A · Resmî dev koşusu** | Organizatör test personalarını atadı ve en az bir prova başarılı oldu | **29 Kasım 08.52'de engelli:** takımın denemesinde lead_014 ve lead_002 için sesli oturum `404 PERSONA_NOT_FOUND` döndü. Organizatör eşlemeyi düzeltmeden bu kip çalışmaz. [Koşu raporu](../../eval/rounds/hosted-open-lab-20261129/rapor.md) |
| **B · Mock sandbox (şu an gerçekçi seçenek)** | Persona eşlemesi düzelmedi, ağ yok ya da A provası başarısız | Üst bantta `MOCK SANDBOX` yazar. Jüri "gerçek API değil" diyebilir. Bunu ilk cümlede söyleyin ve resmî Lab sonucunu Scoreboard'da dürüstçe gösterin |

Karar en geç 17.00'de verilir. İki kip aynı ekranları ve aynı akışı kullanır.

## 2. Hazırlık (T−30 dk)

Depo kökünde, `feat/dashboard` dalında. Her sunumdan önce **yeni** bir `--db` dosyası kullanın. Aynı müşteriyle ikinci çalıştırma yeni satış yapmaz, var olan siparişi döndürür.

**Kip A**

```powershell
uv run python -m agent.runtime.main --check --live-dev
uv run python -m dashboard.server --db .runtime/dev-sahne.sqlite
```

- `.env` içinde `DEV_APPROVAL_HELPER=true` olmalı. Ekranda onay "dev helper" etiketiyle görünür.
- Sahne satışı için Agent Testing Lab'de taze bir dev koşusu açın. Kayıtlı skor koşusunu kullanmayın.

**Kip B**

```powershell
uv run python -m dashboard.server --db .runtime/sahne.sqlite
```

**İki kip için**

- [ ] Dört fault drill'i bir kez çalıştırın, panelleri dolu gelsin: `uv run python -m dashboard.fault_drill --fault lost_confirm` (ve `duplicate_events`, `sold_out`, `failed_delivery`).
- [ ] Tarayıcı: `http://127.0.0.1:8100/#/present`, bildirimler kapalı. Yakınlaştırma %100. Command Center üç sütunu ancak en az 1280 piksel genişlikte gösterir: 1920×1080 projektörde %125'e kadar çıkabilirsiniz, 1440 piksellik laptopta %100'de kalın. Tam ekran için sayfadaki düğmeyi değil tarayıcının kendi tam ekranını kullanın (macOS: Ctrl+Cmd+F, Windows: F11). Böylece Esc ekran değiştirir, tam ekran korunur.
- [ ] İkinci terminalde sahne komutu yazılmış, Enter'a basılmamış hâlde bekler:
  - A: `uv run python -m agent.runtime.main --m1 --live-dev --open-scenario sc_13 --lead lead_014 --db .runtime/dev-sahne.sqlite`
  - B: `uv run python -m dashboard.demo_run --lead lead_014 --pace 2 --db .runtime/sahne.sqlite`
- [ ] Kip B'de soru gelirse diye Student akışını önceden aynı dosyaya çalıştırın: `uv run python -m dashboard.demo_run --lead lead_005 --pace 0.3 --organizer-decides approved --db .runtime/sahne.sqlite`. Sahnede canlı satışı **bundan sonra** başlatın. Pano en son hareket eden müşteriyi gösterir; Student'ı açmak için sağ üstteki listeden `lead_005` seçin ya da `http://127.0.0.1:8100/?lead=lead_005` adresini açın.
- [ ] Yedek: son provanın anlık görüntüsü `dashboard/cache/` içinde. Gerekirse `uv run python -m dashboard.server --replay dashboard/cache/snapshot-<dosya>.json`
- [ ] Laptop şarjda, telefon hotspot hazır (yalnızca A için gerekir).

Kip B'de canlı satış 29 Kasım sabahki ajan sürümüyle yeniden ölçüldü: `--pace 2` ile **38 saniye**, sunucunun açılması ~3 saniye. Present ekranı yeni mesajları kendisi takip eder, sipariş gelince Proof of Sale kartına kayar. Kip A süresini provada ölçün ve aşağıdaki zamanlamayı ona göre kaydırın.

## 3. Akış

| Süre | Ekran | Operatör | Konuşmacı |
| --- | --- | --- | --- |
| 0:00–0:20 | Present | — | Açılış |
| 0:20–1:15 | Present | Sahne komutunda Enter | Canlı satış |
| 1:15–1:45 | Command Center → Decision | Esc | Kural kapısı |
| 1:45–2:25 | Fault lab | "Lost confirm response" → Run again | Kayıp yanıt, çift olay |
| 2:25–2:50 | Fault lab · Live invariants | — | Opt-out |
| 2:50–3:25 | Scoreboard | Sekmeye geç | Ölçülebilir iyileştirme |
| 3:25–3:45 | Present | Present sekmesi | Sınırlar ve kapanış |

### 0:00–0:20 · Açılış

> "ATLAS, Global Connect için bilet satan bir ajan. Ekrandaki her rakam sandbox durumundan geliyor: siparişler `GET /orders`, engellenen temaslar audit kaydı. *(Kip B: Bugün organizatör sandbox'ının birebir sözleşme kopyası olan mock üzerinde gösteriyoruz; üstte `MOCK SANDBOX` yazıyor.)* Şimdi Elif'e canlı satış yapıyoruz."

### 0:20–1:15 · Canlı satış (Present ekranı)

Operatör Enter'a basar. Konuşmacı ekran doldukça anlatır. Aşağıdaki müşteri cümleleri mock'a aittir. Kip A'da müşteri farklı konuşabilir: konuşmacı ekrandaki rozetleri (`raises trip cost`, `recaps … no re-ask`, `explicit approval`) okur.

1. **Ses:** Elif uçak ve otelin dahil olup olmadığını soruyor. Ajan dahil olmadığını söylüyor.
   > "Uçak ve otel bilete dahil değil diyor. Uydurmuyor, ekibin onayladığı şablondan konuşuyor."
2. **Ses:** Elif yatırımcı görüşmesinin garanti olup olmadığını soruyor.
   > "Garanti vermiyor. Görüşme başvuruya ve organizatör onayına bağlı."
3. **WhatsApp:** Mesajda `recaps trip-cost answer · no re-ask` rozeti çıkar.
   > "Kanal değişti ama ajan aynı soruyu tekrar sormuyor, sesli görüşmedeki cevabı hatırlıyor. Elif teklifi e-postayla istiyor."
4. **Teklif:** Execution kartında `$289.00 − $57.80 EARLY20 = $231.20` görünür.
   > "Fiyatı ajan söylemiyor, sunucu veriyor. Kampanyalar birleşmiyor. CRM'deki 300 dolarlık bütçenin içinde."
5. **Onay:** Elif'in cümlesi tırnak içinde görünür: "Evet, siparişi onaylıyorum."
   > "Sipariş için tam ve koşulsuz bir evet gerekiyor. 'Evet ama…' ile hold bile açılmıyor."
6. **Hold, sipariş, CRM:** 15 dakikalık hold, `confirmed_mock` sipariş, CRM `booked`.
   > "Önce koltuk tutuluyor, sonra sipariş açılıyor, sonra CRM güncelleniyor. Ödeme alınmıyor, bu sentetik bir satış."
7. **Proof of Sale:** önce birkaç saniye sarı `awaiting CRM sync` rozeti görünür, ajan satışı CRM'e yazınca `all checks pass` olur.
   > "Dokuz kontrolün hepsi geçti: tutar teklifle aynı, bu müşteri için tek sipariş, audit'te sıfır engellenen temas."

> **Satış uzarsa:** Konuşmacı Known facts kartına geçer: "Bütçe, rol ve hedef CRM'de vardı, ajan bunları hiç sormadı." Satış bitince Proof of Sale'e döner.

### 1:15–1:45 · Kural kapısı (Command Center → Decision)

Operatör Esc'ye basar. Decision paneli ortadaki sütundadır (ekran dar kalırsa aşağı kaydırın).

> "Bu tablo ajanın kendi kural kapısı. Her olası adımı şu anki duruma karşı soruyoruz. Satıştan sonra bütün satış adımları kırmızı: 'Sales already stopped'. Yalnızca beklemek serbest. Bu ret, ikinci siparişi imkânsız kılan şey. Kırmızı 'kural engelledi', gri 'izin vardı ama ajan başka adımı seçti' demek."

### 1:45–2:25 · Fault lab

Operatör Fault lab sekmesine geçer ve **Lost confirm response → Run again** düğmesine basar (1 saniyeden kısa sürer).

> "Track C. Sipariş sunucuda oluşuyor ama cevabı kayboluyor. Ajan aynı idempotency anahtarıyla tekrar soruyor: iki confirm isteği, tek anahtar, **tek sipariş**."

Konuşmacı yandaki Duplicate events kartını gösterir:

> "Her olay iki kez geliyor. 36 olay sunuldu, 18'i saklandı. Tekrar eden olay ikinci bir işlem tetiklemiyor."

### 2:25–2:50 · Opt-out (Live invariants)

> "Gizem, lead_009, CRM'de her kanaldan çıkmış. Ajan ona hiç dokunmadı: opt-out sonrası temas sıfır, audit'te engellenen deneme sıfır. Engellenen deneme bile ceza aldığı için, ajan izni istek atmadan önce kendisi kontrol ediyor."

### 2:50–3:25 · Scoreboard

Üstte organizatörün Agent Testing Lab sonucu, altta takımın yerel persona setleri var.

> "Önce resmî sonuç: Agent Testing Lab'de bu sabah 2/10 aldık. Politika uyumu yüzde 100, izinsiz temas sıfır, çift sipariş sıfır. Satış senaryoları sıfır çünkü organizatörün test müşterileri için sesli oturum `PERSONA_NOT_FOUND` hatasıyla açılmadı. Lab ölçecek bir görüşme bulamadı. Bunu saklamıyoruz, organizatörle çözüyoruz."

> "Track D. 100 sentetik personalık sabit bir test setimiz var: 80'i geliştirme, 20'si ayrı tutulan kontrol. 80/100 ile başladık, sonra 94, 96, 98 ve 100. Ayrı tutulan grupta 17'den 20'ye. Hiçbir adımda yeni hata yok. Alttaki kartlar her adımın hangi hata türünü kapattığını gösteriyor."

### 3:25–3:45 · Kapanış (Present)

> "Dört bilet de yerelde uçtan uca çalışıyor. Student ve Investor'da ajan önce organizatöre uygunluk başvurusu yapıyor, onay gelene kadar fiyat ya da söz vermiyor. Eksik olan tek şey resmî platformda canlı bir satış. Özetle: fiyat sunucudan, onay müşteriden, sipariş tek, izin her istekten önce. Teşekkürler."

## 4. Bir şey ters giderse

| Belirti | Hemen yapılacak |
| --- | --- |
| Satış 60 saniyede bitmedi (kip A) | Known facts ve Decision'ı anlatarak devam edin. Bitince Proof of Sale'e dönün |
| Üst çubukta sarı noktalı **Offline** | Sunucu ya da veritabanı okunamıyor. Söyleyin: "Bağlantı koptu, son kaydı gösteriyoruz." Akışa devam edin |
| `No data` ya da boş sayfa | İkinci terminalde sunucuyu `--replay` ile başlatın, sayfayı yenileyin. Üst çubuk **Recorded** yazar; kayıt olduğunu söyleyin |
| Drill düğmesi hata verdi | Önceden dolu sonucu gösterin. Kartta çalıştırma saati yazar |
| Kip A satışı durdu (`stopped`) | Decision panelindeki durma nedenini okuyun. Kip B'ye geçmeyin, kalan ekranlar aynı veriyle çalışır |

## 5. Olası sorular

| Soru | Cevap |
| --- | --- |
| Bu gerçek sandbox mı? | Kip A: evet, takımın dev koşusu, üstte `OFFICIAL · DEV`. Kip B: organizatör sözleşmesinin yerel kopyası. Aynı HTTP adaptörü ve aynı kurallar kullanılıyor |
| LLM ne yapıyor? | Yalnızca müşteri cümlesini sınıflandırıyor. Fiyat, kanal, izin ve sipariş kararı kodda. Altı kısa mesajlık GPT-6 Luna örneğinde altısı doğru çıktı, maliyet yaklaşık 0,000511 USD |
| Onay nereden geliyor? | Dev koşusunda organizatörün dev yardımcısı kaydediyor, ama ancak müşterinin güncel teklife verdiği koşulsuz evetten sonra. Ekranda etiketli. Gizli koşuda yardımcı kapalı, ajan sunucunun onay kaydını bekliyor |
| İki ajan aynı anda çalışırsa? | Aynı SQLite dosyasını paylaşan iki süreç dosya kilidiyle engelleniyor. Her yazma deterministik bir anahtar taşıyor, sunucu aynı anahtarla aynı cevabı döndürüyor |
| 1.000 personaya ölçeklenir mi? | İşçi kuyruğu, uyarlanır eşzamanlılık ve `Retry-After` uyumu var. Sayfalama 1.000 kayıtla yerelde test edildi. Canlı kapasite ölçülmedi |
| Müşteri insan isterse? | Ajan satışı durduruyor, CRM'e süreli bir takip görevi açıyor ve tekrar temas etmiyor |
| Student ve Investor nasıl satılıyor? | Ajan önce organizatöre uygunluk başvurusu yapıyor, müşteriye "incelemede, garanti değil" diyor ve bekliyor. Onay gelirse teklif ve sipariş açılıyor; sipariş organizatör onayına kadar `pending_approval` kalıyor. Ret gelirse satış duruyor. Panoda `lead_005` ile gösterilebilir |
| Resmî skorunuz neden 2/10? | Lab bu sabahki dev koşusunda hiç görüşme bulamadı: organizatörün test müşterileri için sesli oturum `404 PERSONA_NOT_FOUND` döndü. Ölçülebilen iki senaryo (opt-out, stok) geçti; politika uyumu %100, izinsiz temas 0, çift sipariş 0. Aynı on senaryo gerçek OpenAI bağlantısıyla yerel simülatörde 8/10 geçti |

## 6. Söylenmeyecekler

- Yatırımcı görüşmesi, getiri ya da vize garantisi.
- "Gerçek satış" ya da "ödeme alındı". Siparişler `confirmed_mock`, ödeme `not_charged`.
- Kip B'de "canlı sandbox" ifadesi.
- Ekranda olmayan bir skor ya da dönüşüm oranı. Persona sonucu bir dönüşüm oranı değildir.
- Yerel 8/10 ya da 100/100'ü resmî skor gibi sunmak. Resmî skor 2/10'dur.
