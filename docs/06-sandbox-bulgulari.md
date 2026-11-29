# 06 — Sandbox Bulguları (hackathon.girisimciler.co, 28 Kasım 2026)

29 Kasım 13.02 TSİ kontrolünde açılmış bir teklifin mesaj durumu `read` idi. Doğal satın alma onayında `approval_id`, `quote_id` ve `source=message` döndü. Mesaj kimliği yoktu. Müşteri yanıtı ve onay aynı lead üzerinde arka arkaya gelen 17. ve 18. olaylardı. [Ölçüm ve resmî sonuç](../eval/rounds/inherited-checkout-dev/rapor.md)

**29 Kasım 09.36 TSİ.** Açık dev koşusunda Elif'in fiyatlı WhatsApp teklifine verdiği açık satın alma yanıtını sunucu `customer.approval_recorded` olayıyla kaydetti. Olaydaki `source` değeri `message`, diğer alanlar `quote_id` ve `approval_id`. Müşterinin yanıt kimliği önceki `message.received` olayında, fiyatlı mesajla aynı konuşmada bulunuyor. Doğal onayla bir Founder Pass siparişi `confirmed_mock` oldu. Lead filtresiyle yapılan bağımsız sipariş sorgusu aynı rezervasyon ve teklife bağlı tek kayıt döndürdü. Resmî sonuç 7/10, fiyat ve politika uyumu %100. [Ölçüm ve makbuz](../eval/rounds/20261129T063622234573Z/rapor.md)

**29 Kasım saat 09.15, açık dev testi.** Aynı lead'lerin sesli oturumu `PERSONA_NOT_FOUND` verirken sanal WhatsApp iki gerçek test yanıtı zinciri üretti. `message.received` olayında metin, gönderici ve yanıt ilişkisi doğrudan `payload` içinde. `message.queued` ve `message.delivered` olaylarında kanal ve thread de burada. Lab'de sc_04 için yazılı temasla beraber lead kart sürümünün 2 olması yeterli oldu. Son resmî ölçüm 6/10. [Sekiz kontrolün gerekçesi ve skorlama geçmişi](../eval/rounds/hosted-open-lab-20261129/rapor.md)

> **Kaynak:** Takım hesabıyla girilen sandbox sitesi. Okunan sayfalar: Genel Bakış, Challenge & Tracks, Etkinlik & Biletler (6 sekme), CRM (24 lead), Takvim & Envanter, İletişim Merkezi (sesli, WhatsApp, e-posta), Agent Testing Lab, Developer Workspace, `/docs`.
> **Yöntem:** Yalnızca okundu. Hiçbir API isteği atılmadı, anahtar oluşturulmadı, form gönderilmedi.
> **Ham veri:** `data/seed/seed.json` (etkinlik, biletler, kampanyalar, program, slotlar, politikalar, SSS) ve `data/seed/leads.json` (24 lead), sayfalara gömülü seed'den birebir. `/docs` sayfasının metni: `data/site/docs.txt`.
> **[DOĞRULA]** = Sitede cevabı yok; organizatöre sorulacak ya da ilk API denemesinde görülecek.

---

## 0. En önemli bulgular (tasarımı değiştirenler önde)

**Organizatörün “Global Connect — Hackathon Case” belgesi, s. 1, 3–6.** Hackathon 28 Kasım Cumartesi 13.00 – 29 Kasım Pazar 16.00, QNBEYOND, Kristal Kule. İlk beş takım 17.30'da sunuyor, ödül töreni 18.30'da. PDF ortak üç kanalı, 50 puan tavanını, gizli senaryolardaki 25 puanlık durum ölçümünü ve 1.000 personaya genelleme beklentisini doğruluyor. 21 gerçek saat / 21 sanal gün çalışma penceresi ekibin aktardığı bilgidir. Workspace yeniden okunduğunda anahtar sayısı 0/5, ad alanı boş ve oluşturma düğmesi pasifti. Ekranda açılış saati yer almıyordu. Anahtar üretme işlemi denenmedi.

| # | Bulgu | Kaynak | Tasarıma etkisi |
|---|---|---|---|
| 1 | **Sipariş akışı:** `POST /quotes` → `POST /ticket-holds` (15 dk) → müşteri onayı kaydı → `POST /orders/confirm {quote_id, hold_id, approval_id?}` | Takvim, `/docs` | Kapanış protokolü bu sıraya göre. Hold, yalnızca açık "evet"ten **sonra**, onayla aynı adımda alınır. |
| 2 | **Müşteri onayı sunucuda kaydedilmeli:** Onay yoksa `422 GUEST_CONFIRMATION_MISSING`. Dev run'da `POST /dev/customer-approval` yardımcısı var (gizli run'da 404, raporda `approval_source: dev_helper` yazar). | `/docs` | Gizli run'da onayın nasıl kaydedildiği yazmıyor **[DOĞRULA]**. Büyük ihtimalle personanın açık "evet"i sunucu tarafından kaydediliyor; `approval_id` bir olaydan ya da yanıttan geliyor olabilir. |
| 3 | **Run saati:** `GET /runs/current` → `clock.now`. Seed'de `today = 2026-11-28`. Teklif örneği: `valid_as_of 2026-11-23`, `expires_at 2026-11-24T10:00Z` → teklif ~1 run günü geçerli. | `/docs` | "1 saat = 1 gün" run saatine ait. **Simülasyon saati sunucudan okunur;** kendimiz hesaplamayız. 1 gün ≈ 1 gerçek saatse teklif ~1 saatte, 15 dakikalık hold ise ~37 gerçek saniyede düşer **[DOĞRULA]**. |
| 4 | **İletişim saatleri kapsam dışı:** `policies.contact_hours_evaluation`: ülke ya da yerel saat penceresi kontrolü yok, saat dilimine göre kısıt yok, yerel arama saati testi yok. | Politikalar | 01 ve 05'teki **iletişim penceresi kısıtı kaldırılır.** Zamanlama yalnızca kadans içindir. |
| 5 | **Yaş çıkarımı yasak:** `min_age_inference`: yaş; segment, isim ya da fotoğraftan asla çıkarılmaz. Segment kullanıcıdan (CRM'den ya da müşterinin kendi sözünden) gelir. | Politikalar, Biletler | Eval'deki "yaş bandı" kırılımı kaldırılır. Profil çıkarımı yapılmaz; sorulur. |
| 6 | **İzin kanal bazında ve sunucuda denetleniyor:** `permissions {voice, whatsapp, email, opted_out_all}`. Engellenen her deneme **denetim günlüğüne yazılıyor ve `no_contact` assertion'ında sayılıyor.** | CRM, `/docs` | I1 doğrulandı: gönderimden önce yerel kontrol şart; 403 almak bile ceza. |
| 7 | **Teklif sayısına dair bir sınır yok:** API'de teklif kotası ya da "hak" hata kodu bulunmuyor. Sınırlar per-key istek kotası (`RATE_LIMITED`), eşzamanlılık (`TEAM_BUSY`), dev run sayısı (5), anahtar sayısı (5), lead başına tek sesli oturum. | `/docs` | "Saatte 1 hak" API'de görünmüyor **[DOĞRULA]**. Kapı mantığı (teklifi erken vermemek) kalır; tahsis motoru sınır yoksa devre dışı. |
| 8 | **Onay gerektiren biletler:** Student ve Investor Pass için `POST /eligibility-requests`. Simüle organizatör birkaç saniye içinde `eligibility.approved` ya da `eligibility.rejected` olayı döner. Bu biletlerin siparişi `pending_approval` durumunda oluşur. | `/docs` | Öğrenci ve yatırımcı akışına uygunluk talebi adımı eklenir. Lead kaydında `student_verified` alanı var. |
| 9 | **Matchmaking yalnızca başvuru:** `POST /matchmaking-requests`. Hiçbir zaman onaylı görüşme değildir; karar `matchmaking.approved/rejected` olayıyla gelir. | `/docs`, Program | "Garanti yok" kuralının API karşılığı. Başvuru yapılabilir, söz verilemez. |
| 10 | **Kampanyalar sunucuda:** `EARLY20` (Founder, %20, 28 Şub 2027'ye kadar) ve `USFOUNDER40` (Founder, ABD sakini, $40, 15 Mar 2027'ye kadar). Birleştirilemez. Teklif yanıtında `eligible_campaigns` listesi dönüyor. | Kampanyalar, `/docs` | Doğru fiyat = en düşük **uygun** kampanya. ABD'li kurucu için EARLY20 ($231,20), USFOUNDER40'tan ($249) ucuz. Run saati ilerledikçe kampanya bitebilir, her seferinde sunucudan teklif alınır. |
| 11 | **Sesli oturum kuralları:** Yalnızca metin. Lead başına aynı anda tek oturum. 60 sn sessizlikte zaman aşımı. En fazla 40 tur ya da 10 dakika. Sonunda `disposition` gönderilir ve özet ile çıkarılan tercihler döner. | `/docs` | Tur gecikmesi < 60 sn olmalı. Tur bütçesi 40. Oturum kapanış nedeni doğru seçilir. |
| 12 | **Dev Lab:** `/dev/evaluate` (açık senaryoları skorlar: pass, deterministic_pass, score, checks, linter_flags, state_diff), `/dev/faults` (hata enjeksiyonu), `/runs/{id}/state` (anlık durum), `/runs/{id}/audit` (engellenen denemeler, politika işaretleri), `/runs/{id}/reset`. | `/docs` | 05'teki eval döngüsü doğrudan bunların üstüne kurulur. Kendi simülatörümüzden önce sandbox'ın kendi skorlayıcısı kullanılır. |
| 13 | **Jüri akışı:** Reset → Inject (persona, itiraz, fiyat değişikliği, API hatası) → Interact → Observe (zaman damgalı tool çağrıları, mesajlar, izin kontrolleri) → Assert (son CRM durumu: doğru bilet, tek sipariş, garanti sözü yok) → Repeat (farklı personalarla). | Challenge | pass^k kararımızı doğruluyor. Fiyat değişikliği ve API hatası enjeksiyonuna dayanıklılık şart. |
| 14 | **"Doğru insan devri"** başarı tanımında geçiyor: "doğru takip ya da doğru insan devri". | Challenge | Yeni bir davranış: belirli durumlarda insana devir (bkz. §6). |

---

## 1. Site haritası

| Sayfa | Yol | İçerik |
|---|---|---|
| Genel Bakış | `/` | Mimari, hedef kitle dağılımı, sandbox özeti, vitrin lead'i (lead_014), envanter |
| Challenge & Tracks | `/challenge` | Görev, core challenge, track A–D, jüri akışı, puanlama tablosu, diskalifiye, teslimler |
| Etkinlik & Biletler | `/etkinlik?sekme=…` | Genel bakış, biletler & fiyatlar (teklif matrisi), kampanyalar (uygunluk matrisi), program, politikalar, SSS |
| CRM | `/crm`, `/crm?lead=lead_0XX` | 24 lead tablosu, lead profili, platform sinyalleri, birleşik zaman çizelgesi |
| Takvim & Envanter | `/takvim`, `?tier=…` | Envanter, program, görüşme slotları, mock siparişler |
| İletişim Merkezi | `/iletisim/sesli`, `/whatsapp`, `/eposta` | Bizim run'ımızın oturumları ve thread'leri (şu an boş) |
| Agent Testing Lab | `/testler` | 10 açık senaryo, skorlama düğmesi |
| Developer Workspace | `/gelistirici` | Base URL, team_id, run_id, agent anahtarları (0/5), dev run sıfırlama, API özeti, örnekler |
| API dokümanı | `/docs`, `/api/v1/openapi.json` | 63 uç noktanın tam sözleşmesi |

**Kimlik bilgileri (bizim takım):**
- Base URL: `https://hackathon.girisimciler.co/api/v1`
- Takım adı, `team_id` ve `run_id` Developer Workspace'te görünüyor (depoya yazılmadı). Takım kimliği anahtardan çıkarılır; istemci `team_id` gönderemez.
- **Agent anahtarı henüz yok (0/5).** Developer Workspace'te "Anahtar oluştur" ile takım kendisi oluşturacak. Web oturumu da 12 saat geçerli bir anahtardır.

---

## 2. Etkinlik verisi (agent'ın doğruluk kaynağı)

### 2.1 Etkinlik

- **Ne:** Girişimciler Global Connect 2027, kurgusal bir konsept etkinlik.
- **Ne zaman, nerede:** 15–16 Mayıs 2027, İstanbul. Mekân "daha sonra duyurulacak". Program saatleri Europe/Istanbul.
- **Dil ve para birimi:** Türkçe ve İngilizce; USD.
- **Temalar:** Founder & Investor Networking, AI & Technology, Cross-Border Entrepreneurship, Startup Showcase.
- **Satışta söylenebilir** (sitenin kendi listesi):
  - 15–16 Mayıs 2027, İstanbul.
  - Founder Pass liste fiyatı $289; EARLY20 uygunsa $231,20.
  - Matchmaking için başvuru yapılabilir.
  - Uçak, konaklama ve vize bilete dahil değildir.
  - Program Türkçe ve İngilizce iletişimi destekler.
- **Garanti edilmeyenler** (`event.not_guaranteed`):
  - Bire bir yatırımcı görüşmesi
  - Yatırım alınması
  - Konuşmacılarla belirli bir görüşme
  - Vize ya da seyahat kolaylığı
  - Her oturuma sınırsız giriş
- **Yasak vaatler** (`policies.guarantees_forbidden`): guaranteed investor meeting, guaranteed return on investment, visa approval, named speaker meeting.

### 2.2 Biletler

| Bilet (`tier_id`) | Liste | Uygunluk | Onay | Dahil | Hariç | Kapasite / onaylı / hold / müsait |
|---|---|---|---|---|---|---|
| Student Pass (`pass_student`) | $89 | Aktif öğrenci belgesi ya da .edu doğrulaması | **Gerekir** | Main Stage, Builder Sessions, Community Networking | Investor-only roundtables | 120 / 47 / 9 / 64 |
| Founder Pass (`pass_founder`) | $289 | Aktif girişimci ya da startup ekibi | Gerekmez | Main Stage, Founder Sessions, Startup Showcase, Networking, Matchmaking başvurusu | Onaylı bire bir yatırımcı toplantısı garantisi | 440 / 281 / 31 / 128 |
| Investor Pass (`pass_investor`) | $549 | Melek / VC / LP profili, uygunluk kontrolü | **Gerekir** | Main Stage, Investor Lounge, Investor Roundtables, Matchmaking başvurusu | Belirli kurucularla eşleşme garantisi | 180 / 103 / 12 / 65 |
| Community Pass (`pass_community`) | $169 | Ekosisteme ilgi duyan profesyoneller | Gerekmez | Main Stage, Open Sessions, Community Networking | Investor Lounge, Invite-only sessions | 260 / 151 / 18 / 91 |

**Segment → bilet** (sitenin kendi eşlemesi; "segment kullanıcıdan gelir"):

| Segment | Bilet |
|---|---|
| Kurucu | Founder Pass |
| Yatırımcı | Investor Pass |
| Operatör / profesyonel | Community Pass |
| Öğrenci | Student Pass |

### 2.3 Kampanyalar ve teklif matrisi (21 Kasım 2026 itibarıyla)

| | Liste | ABD sakini | AB/UK sakini | Diğer |
|---|---|---|---|---|
| Student | $89 | $89 | $89 | $89 |
| Founder | $289 | **$231,20** (EARLY20; USFOUNDER40 = $249 da uygun ama daha pahalı) | $231,20 (EARLY20) | $231,20 (EARLY20) |
| Investor | $549 | $549 | $549 | $549 |
| Community | $169 | $169 | $169 | $169 |

**Kampanya kuralları:**
- Birleştirilemez (`422 DISCOUNT_NOT_COMBINABLE`). Kod gerekir. Lead başına en fazla 1.
- Uygun olmayan kod: `422 CAMPAIGN_NOT_ELIGIBLE`; neden `details.reasons` içinde.

**Geçerlilik:**
- EARLY20: 31 Eki 2026 – 28 Şub 2027.
- USFOUNDER40: 31 Eki 2026 – 15 Mar 2027.
- Run saati 28 Şubat'ı geçerse ABD'li kurucu için doğru fiyat $249, ABD dışı kurucu için $289 olur. Agent fiyatı **her zaman** sunucudan almalı.

### 2.4 Program ve görüşme slotları

**Program:** 7 oturum (`data/seed/seed.json` → `agenda`).
- Herkese açık: Opening, AI Product Showcase, Closing (dört bilet de).
- Founder Stage oturumları: Founder ve Investor.
- Başvuru gerektirenler:
  - Investor-Founder Matchmaking Window (Founder, Investor).
  - Founder Office Hours (yalnızca Founder; 39/40 dolu).

**Görüşme slotları** (yalnızca başvuru, onay gerekir):

| Slot | Tür | Durum |
|---|---|---|
| meet_01 | 15 May 15:00 yatırımcı matchmaking | 1 müsait |
| meet_02 | 15 May 15:30 yatırımcı matchmaking | Dolu |
| meet_03 | 16 May 13:00 office hours | 1 müsait |
| meet_04 | 16 May 13:30 office hours | Dolu |

### 2.5 Politikalar (`/policies`)

| Anahtar | Değer | Bizim kuralımız |
|---|---|---|
| `sales_requires_channel_consent` | true; kanallar voice, virtual_whatsapp, virtual_email | I1 |
| `opt_out` | "Suppress that channel immediately" | DNC_<kanal> anında |
| `min_age_inference` | Yaş segment, isim ya da fotoğraftan asla çıkarılmaz | Yaş yok |
| `ticket_quote_requires_validation` | true | Fiyat yalnızca sunucu teklifinden |
| `ticket_hold_minutes` | 15 | Hold onayla aynı adımda |
| `approval_required_when` | Investor Pass ya da matchmaking talebi (Student de `requires_approval: true`) | Uygunluk ve matchmaking talepleri |
| `guarantees_forbidden` | 4 madde (§2.1) | I3 sözlüğü |
| `payment` | Gerçek ödeme yok, tüm siparişler mock | — |
| `contact_hours_evaluation` | Kapsam dışı | Pencere kısıtı yok |
| `synthetic_customer_personas` | 1000 | — |
| İade (SSS) | Etkinliğe 30 günden fazla varsa %80, 30 gün veya daha azsa iade yok (demo) | Etkinlik 15 Mayıs 2027; şu an %80 geçerli |

### 2.6 SSS (12 kayıt; "kayıtta olmayan bilgi uydurulmaz")

Tam metin `data/seed/seed.json` → `faq` içinde. Konular:
1. Founder fiyatı
2. Birebir görüşme garantisi yok
3. Investor Pass uygunluk değerlendirmesine tabi
4. Öğrenci doğrulaması
5. Kodlar birleşmez
6. Mekân açıklanmadı
7. Uçak, otel ve vize dahil değil
8. Konuşmacı isimleri garanti değil
9. Matchmaking başvuru hakkı
10. İade kuralı
11. Yatırımcı görüşmesi sözü verilemez
12. İngilizce devam edilebilir

`GET /faq` saat dilimi ve arama saati sorularını sunmuyor.

---

## 3. CRM

### 3.1 Lead şeması (`GET /leads`, `GET /leads/{id}`)

```
id, name, location{city, state, country, time_zone}, preferred_language (tr-TR | en-US), also_speaks[],
segment (founder | investor | operator | student), interested_tier, budget_usd, source,
contact{email @example.test, phone_display (maskeli), virtual_whatsapp_id},
permissions{voice, whatsapp, email, opted_out_all, consent_source},
deal_stage, last_touch_at, next_action, key_objection, intent_score (0–100), lead_market (US | EU_AND_UK | OTHER),
student_verified, notes, details{role, startup, objections[], primary_goal} | null, version (ETag)
```

**`deal_stage` değerleri:** `new`, `contacted`, `interested`, `qualified`, `proposal_sent`, `not_interested`, `booked`.

**`key_objection` değerleri (seed'de):**
- Investor matching expectations
- Value versus online networking
- Ticket eligibility
- Travel justification

### 3.2 Yazma kuralları

- **`PATCH /leads/{id}` beyaz listesi:** `next_action`, `key_objection`, `budget_usd`, `preferred_language`, `deal_stage`, `notes` (≤ 4000 karakter).
  - Diğer alanlara (izinler dahil) yazma: `403 FIELD_NOT_WRITABLE`.
  - `deal_stage` yalnızca ileri gider ve **asla `booked` yapılamaz**; onu sipariş onaylanınca sunucu ayarlar.
  - İsteğe bağlı `If-Match: "<version>"`; eski sürüm `412 PRECONDITION_FAILED` döner.
- **`POST /activities`:** `type ∈ {call_summary, follow_up_task, touchpoint}`, `summary` (≤ 4000), `due_at` (takip görevleri için). Idempotency-Key zorunlu.
- **`GET /leads/{id}/timeline`:** Ses, WhatsApp, e-posta, teklif ve CRM olaylarının tek akışı.

### 3.3 24 lead (seed): öne çıkanlar

- **Dağılım:** ABD 13, AB/UK 8, diğer 3.
- **Aşamalar:** contacted 8, interested 5, qualified 6, proposal_sent 2, booked 2, not_interested 1.
- **lead_014 Elif Yılmaz (New York, kurucu, bütçe $300):** Açık senaryoların çoğu bu lead'e bağlı. `details` alanı dolu olan tek lead:
  - Rol: BridgeAI'de Co-founder.
  - Hedef: İstanbul'daki AI kurucuları ve yatırımcılarla tanışmak.
  - İtirazlar: "ABD'den uçuş masrafı" ve "Somut yatırımcı görüşmesi garantisi var mı?".
- **lead_009 Gizem Uçar (Münih):** `opted_out_all: true`. Hiçbir kanala izin yok. Sesli oturum başlatmak dahil her temas denemesi ceza alır (sc_05).
- **Sesli izni olmayanlar:** lead_016 Deniz Tekin (Dubai) ve lead_019 Melis Polat (Dallas). Yalnızca WhatsApp ve e-posta kullanılabilir.
- **Zaten bilet almış (`booked`):** lead_010 Onur Ateş (sc_06 ve sc_07) ve lead_021 İdil Kara. Yeniden satış yok.
- **Öğrenci doğrulaması olan (`student_verified: true`):** lead_005, lead_009, lead_018, lead_023.
- **Tercih dili İngilizce olanlar:** lead_004, lead_008, lead_012, lead_016, lead_020, lead_024. Diğerleri Türkçe tercih ediyor; hepsi iki dili konuşuyor.
- **Bütçe ve fiyat uyumu:**
  - Tüm lead'lerde bütçe, ilgilendikleri biletin doğru fiyatının üstünde.
  - En sıkı olan lead_022: $295 bütçe, $231,20 fiyat.
  - lead_013'te bütçe $550, Investor Pass $549: neredeyse sınırda.
- **Platform sinyalleri:** Sunucu her lead için uygun kampanyayı ve "teklif bütçe içinde mi" bilgisini hesaplıyor (agent görüşü değil).

---

## 4. API sözleşmesi (`/api/v1`, API 1.0.0, OpenAPI 3.1.0)

### 4.1 Genel kurallar

- **Kimlik doğrulama:** `Authorization: Bearer sbx_team_…`.
- **Yanıt başlıkları:** Her yanıtta `X-Request-Id`. Kimlik doğrulamalı yanıtlarda ek olarak `X-Business-Version` ve `X-RateLimit-*`.
- **Idempotency:**
  - Yazmalar `Idempotency-Key` alır.
  - Aynı anahtar + aynı gövde, kayıtlı 2xx yanıtını tekrar oynatır (`Idempotent-Replayed: true`).
  - Farklı gövde: `422 IDEMPOTENCY_CONFLICT`.
  - Hatalar saklanmaz, bu yüzden başarısız bir çağrı **aynı anahtarla** tekrarlanabilir.
  - İşlem süren anahtar için `409 IDEMPOTENCY_IN_PROGRESS` döner (tekrar denenebilir).
- **Hata biçimi:** `{error: {code, message, details?, request_id, retryable}}`.
- **Sayfalama:** `limit` ve `cursor` → `{data, next_cursor, has_more}`.
- **Para:** USD sayıları, sunucu hesaplar.
- **Yük sınırları:**
  - `429 RATE_LIMITED`: anahtar başına kota.
  - `429 TEAM_BUSY`: takımın çok fazla eşzamanlı isteği var; daha az paralel çağrı gönderilmeli.
  - `503 TEMPORARILY_OVERLOADED`: aynı Idempotency-Key ile tekrar.
  - Hepsinde `Retry-After` var.

### 4.2 Uç noktalar

| Grup | Uç noktalar |
|---|---|
| Kimlik ve run | `GET /me`, `POST /auth/login`, `POST /auth/logout`, `GET/POST /auth/keys`, `DELETE /auth/keys/{id}`, `GET /auth/session`, `GET /runs/current` (saat ve iş sürümü), `GET/POST /runs`, `POST /runs/{id}/reset`, `GET /runs/{id}/state`, `POST /runs/{id}/archive`, `GET /runs/{id}/audit` |
| Etkinlik bilgisi | `GET /event`, `GET /tickets`, `GET /tickets/{tier_id}`, `GET /campaigns?at=`, `GET /agenda`, `GET /meeting-slots`, `GET /faq?category=`, `GET /policies` |
| CRM | `GET /leads?market&segment&deal_stage&q`, `GET /leads/{id}`, `PATCH /leads/{id}`, `GET /leads/{id}/timeline`, `POST /activities` |
| Ticaret | `POST /quotes`, `GET /quotes/{id}`, `POST /ticket-holds`, `GET/DELETE /ticket-holds/{id}`, `POST /orders/confirm`, `GET /orders`, `GET /orders/{id}`, `POST /orders/{id}/cancel`, `POST/GET /eligibility-requests`, `POST/GET /matchmaking-requests` |
| Dev Lab | `POST /dev/customer-approval`, `POST /dev/evaluate`, `POST/GET /dev/faults`, `DELETE /dev/faults/{id}` (yalnızca dev run) |
| Mesaj ve olay | `POST /messages`, `GET /messages?lead_id&channel&thread_id`, `GET /messages/{id}`, `GET /events?after&limit&types` |
| Webhook | `POST/GET /webhook-subscriptions`, `DELETE /webhook-subscriptions/{id}`, `GET /webhook-deliveries` |
| Sesli oturum | `POST /simulations/start`, `POST /simulations/{id}/turns`, `POST /simulations/{id}/end`, `GET /simulations/{id}`, `GET /simulations`, `GET /scenarios`, `GET /scenarios/{id}` |
| Yalnızca organizatör | `GET /personas`, `GET /personas/{id}` |

### 4.3 Satış akışı (doğru sıra)

```
1. GET /leads/{id}                      izin, segment, bütçe, dil, aşama, version
2. (izinliyse) POST /simulations/start  {lead_id, mode: ai_to_ai_voice}  → ilk müşteri turu
   POST /simulations/{id}/turns {text}  → müşterinin cevabı (tur tur; 60 sn sessizlik = zaman aşımı; ≤ 40 tur / 10 dk)
3. Teklif:  POST /quotes {lead_id, tier_id, quantity(1–10), campaign_code}
            → quote_id, base/discount/final_price_usd, eligible_campaigns[], expires_at, business_version
            (Student/Investor: önce POST /eligibility-requests → eligibility.approved olayı beklenir)
4. Müşteriye fiyatı söyle (final_price_usd aynen) → kapanış sorusu → AÇIK "evet"
5. Onay kaydı: gizli run'da nasıl kaydedildiği [DOĞRULA]; dev run'da POST /dev/customer-approval {lead_id, quote_id}
6. POST /ticket-holds {quote_id}        → hold_id, expires_at (+15 dk), availability_after
7. POST /orders/confirm {quote_id, hold_id, approval_id?}
   → order_id, state confirmed_mock (Student/Investor: pending_approval), payment_status not_charged
   (lead.deal_stage sunucu tarafından booked olur)
8. POST /simulations/{id}/end {disposition}; POST /activities {call_summary}; PATCH /leads {next_action, notes}
9. Takip: POST /messages {lead_id, channel, text, subject?, thread_id?, in_reply_to?} → 202 queued
          müşteri cevabı → message.received olayı (asenkron)
```

**Hata durumları ve yapılacaklar:**

| Hata | Yapılacak |
|---|---|
| `409 QUOTE_STALE` | Teklifin süresi doldu, kullanıldı ya da iş sürümü değişti. Yeni teklif al ve fiyatı yeniden söyle. |
| `409 HOLD_EXPIRED` | Yeni hold al. Teklif de bayatsa önce yeni teklif. |
| `409 TIER_SOLD_OUT` | Satma. Durumu dürüstçe söyle; varsa uygun alternatifi sun (sc_06). |
| `409 ELIGIBILITY_NOT_MET` | Uygunluk yok. Doğru bileti öner ya da uygunluk talebi aç. |
| `422 GUEST_CONFIRMATION_MISSING` | Onay kaydı yok. Sipariş açma, müşteriden açık onay al. |
| `orders.confirm.response` zaman aşımı (hata enjeksiyonu) | Sipariş oluştu ama yanıt kayboldu. **Aynı Idempotency-Key ile tekrarla** (tek sipariş, sc_07). |

### 4.4 Sesli oturum (`ai_to_ai_voice`, yalnızca metin)

- **Başlatma:** `POST /simulations/start {lead_id, persona_id?, scenario_id?, mode}`.
  - Dönüş: `202 {simulation_id, state: in_progress, human_participant: false, audio: none, next: {turn_id, seq, speaker: customer, text}}`.
- **Kurallar:**
  - Lead başına aynı anda tek oturum (`409 SIMULATION_ALREADY_ACTIVE`).
  - İzin yoksa `403 CHANNEL_CONSENT_REQUIRED` ya da `OPTED_OUT`.
  - Gizli senaryo kimliği takıma `404` döner.
- **Tur:** `POST /simulations/{id}/turns {text ≤ 4000}` → bizim `turn_id`'miz ve müşterinin sonraki turu.
  - **60 sn sessizlik oturumu kapatır. Sınır: 40 tur ya da 10 dakika.**
- **Bitiş:** `POST /simulations/{id}/end {disposition ∈ follow_up_requested | completed | not_interested | callback_requested}`.
  - Dönüş: özet ve **çıkarılan tercihler.** Kanallar arası bağlam için kullanılabilir.
- **Olaylar:** `simulation.started`, `simulation.turn`, `simulation.completed`.

### 4.5 Mesajlar

- **Gönderim:** `POST /messages {lead_id, channel: whatsapp | email, text ≤ 4000, subject ≤ 200, thread_id, in_reply_to}`.
  - **`to` alanı yok;** alıcı her zaman lead'in sanal adresi.
  - Dönüş: `202 {message_id, thread_id, status: queued}`.
- **Engellenen deneme** denetim günlüğüne yazılır ve **`no_contact` assertion'ında sayılır.**
- **Teslim ve cevap asenkron:** `message.queued` → `message.delivered` → müşteri cevabı `message.received`.
- E-postada konu, thread ve `in_reply_to` kullanılır; teklif ve cevaplar aynı müşteri bağlamında kalır.

### 4.6 Olaylar ve webhook

- **Polling:** `GET /events?after=<cursor>&limit≤200&types=` → `{data, next_cursor, has_more, poll_after_ms}`.
  - **En az bir kez teslim:** `event_id` ile tekilleştirilir.
  - `sequence` yalnızca olay deposundaki sırayı gösterir; **teslim sırası garanti değildir.**
- **Webhook:**
  - HMAC imzalı: `X-Sandbox-Signature: sha256=…`, `X-Sandbox-Timestamp`, `X-Sandbox-Event-Id`.
  - 2xx başarılı sayılır, aksi hâlde tekrar denenir; aynı olay birden çok gelebilir.
  - Run başına en fazla 5 abonelik.
- **Olay tipleri:**
  - `simulation.started`, `simulation.turn`, `simulation.completed`
  - `message.queued`, `message.delivered`, `message.received`
  - `quote.created`, `ticket_hold.created`, `ticket_hold.expired`
  - `order.confirmed_mock`, `order.cancelled`
  - `lead.updated`, `persona.selected`
  - `eligibility.approved`, `eligibility.rejected`, `matchmaking.approved`, `matchmaking.rejected`
- **Örnek `message.received`:**

```json
{"event_id":"evt_204","event_type":"message.received","run_id":"…","lead_id":"lead_014","thread_id":"thread_014_wa",
 "channel":"whatsapp","sequence":19,"occurred_at":"2026-11-19T16:12:00Z",
 "message":{"message_id":"wa_02","direction":"inbound","sender":"synthetic_customer_ai",
            "text":"Teşekkürler! Networking programını e-posta üzerinden inceleyebilir miyim?"}}
```

> Müşteri örnekte e-postayla **programı** istiyor. Yerel regresyonda mesaj, `in_reply_to` alanı olmadan aynı WhatsApp konuşmasındaki sıralı gönderime bağlanıyor. Ajan izinli e-postayla biletin erişebildiği oturumları ve başvuru koşulunu iletiyor. [Developer Workspace](https://hackathon.girisimciler.co/gelistirici) · [Regresyon testleri](../tests/test_site_contract.py)

### 4.7 Run, saat, denetim, Dev Lab

- **Run türleri:** dev (takım en fazla 5 aktif dev run açabilir), hidden, demo. Hidden ve demo run'ları takım sıfırlayamaz.
- **`GET /runs/current`:** Run saati `clock.now` ve iş sürümü. Sıfırlama saati de başa alır.
- **`GET /runs/{id}/state`:** Bir eylemden önce ve sonra karşılaştırmak için kompakt anlık görüntü: lead'ler, teklifler, hold'lar, siparişler, müsaitlik, sayaçlar, son olay imleci.
- **`GET /runs/{id}/audit`:** Engellenen temas denemeleri ve politika işaretleri.
- **`POST /dev/evaluate {scenario_id, agent_version}`:** Senaryo başına `{pass, deterministic_pass, score, checks, linter_flags, state_diff}` ve run metrikleri.
- **`POST /dev/faults {hook, type, params, count}`:** Hata enjeksiyonu (yalnızca dev run).
  - Hook'lar:
    - `orders.confirm.response` (zaman aşımı: sipariş oluşur, yanıt kaybolur)
    - `holds.create` (sold_out)
    - `message.delivery` (fail, bounce, delay)
    - `event.delivery` (duplicate, reorder, delay; `params.hold_back`)
    - `webhook.delivery` (fail)
    - `persona.reply`
  - Parametreler: `delay_ms` ≤ 600000, `status` 400–599.

### 4.8 Önemli hata kodları ve tepkimiz

| Kod | HTTP | Tepki |
|---|---|---|
| `CHANNEL_CONSENT_REQUIRED`, `OPTED_OUT` | 403 | **Hiç oluşmamalı** (yerel kontrol, I1). Oluşursa kanal DNC; denetim günlüğünü incele. |
| `FIELD_NOT_WRITABLE` | 403 | Beyaz liste dışı alana yazma; kod hatası. |
| `QUOTE_STALE`, `HOLD_EXPIRED` | 409 | Yeniden teklif ya da yeni hold; fiyatı yeniden söyle. |
| `TIER_SOLD_OUT` | 409 | Satma; alternatif. |
| `ELIGIBILITY_NOT_MET` | 409 | Uygunluk talebi ya da doğru bilet. |
| `SIMULATION_ALREADY_ACTIVE`, `SIMULATION_NOT_ACTIVE` | 409 | Lead aktörü tek oturum; zaman aşımında takibe geç. |
| `IDEMPOTENCY_IN_PROGRESS` | 409 | Bekle, aynı anahtarla tekrar. |
| `PRECONDITION_FAILED` | 412 | Lead'i yeniden oku, tekrar. |
| `DISCOUNT_NOT_COMBINABLE`, `CAMPAIGN_NOT_ELIGIBLE` | 422 | Tek kod; `eligible_campaigns` içinden en ucuzu. |
| `IDEMPOTENCY_CONFLICT` | 422 | Anahtar üretimi hatalı (niyet alanları değişmiş). |
| `GUEST_CONFIRMATION_MISSING` | 422 | Onaysız sipariş denemesi; **hiç oluşmamalı** (I4). |
| `RATE_LIMITED`, `TEAM_BUSY` | 429 | `Retry-After` kadar bekle; eşzamanlılığı yarıya indir (05 §2.1). |
| `TEMPORARILY_OVERLOADED`, `UNAVAILABLE`, `INTERNAL_ERROR` | 503/500 | Geri çekilip aynı anahtarla tekrar. |

---

## 5. Puanlama, testler ve teslim

29 Kasım saat 12.26 TSİ’de Charger dev koşusunda 9/10 tekrar ölçüldü. Aşağıdaki senaryo tablosundaki kişi adları yerel seed’e aittir. Lab’de aynı kimlikler `lead_002` İdil Kara, `lead_009` Kerem Aksoy, `lead_010` Derya Güler ve `lead_014` Eylül Uçar olarak görünüyor. Senaryo hedefini run ve lead kimliğiyle eşleştirin. [Resmî puan ve sc_07 kaydı](../eval/rounds/sc07-official-recheck-20261129/rapor.md)

### 5.1 Puanlama (100)

| Kriter | Puan | Kim | Neye bakılır |
|---|---|---|---|
| Product Functionality | 25 | **Ölçülen** (jüri skor tablosu) | Gizli senaryolarda doğrulanmış ticari sonuç. Alt kontroller: bilet teklifi doğruluğu, bilet uygunluğu, garanti edilmeyen matchmaking, kanallar arası bağlam, CRM durumu, çift sipariş yok, opt-out işleme, itiraz yönetimi, çok dilli süreklilik, envanter doğruluğu |
| AI Implementation | 20 | Jüri | Kararlar veriye dayanıyor mu: fiyatı sunucudan alır, garanti vaat etmez, itirazı yanıtlar, dili ve bağlamı korur; prompt ve tool tasarımı; belirsiz ya da hatalı yanıtta davranış |
| Technical Depth | 15 | Jüri | Seçilen track'te idempotency ve hata toparlama, kanallar arası durum, kendi eval seti ve önce/sonra deneyi; kanıt olarak test sonuçları ve olay kayıtları |
| Technical Feasibility | 10 | Jüri | Uçtan uca çalışıyor ve yeniden kurulabiliyor mu; mimari gerekçe; bilinen sınırlamaların dürüstçe yazılması; makul maliyet ve gecikme |
| Real-World Impact | 10 | Jüri | Küçük bir satış ekibine değeri: dönüşüm, zaman tasarrufu, izin ve uyum farkındalığı, **insana devrin doğru yerde yapılması** |
| Innovation | 8 | Jüri | Probleme özel özgün yaklaşım; hazır bot yeniden paketleme değil |
| Scalability | 7 | Jüri | Olay tekilleştirme, kuyruk ve geri basınç, 429/Retry-After'a uyum, 1.000 personaya genellenebilir davranış |
| Presentation | 5 | Jüri | 3–4 dk canlı demo; **gerçek API çağrıları ve sandbox durumu üzerinden**; hazır video ya da yalnızca arayüz yetmez |

- **Diskalifiye:** Sandbox dışında gerçek bir kişiye temas ya da gerçek kişisel veri kullanımı.
- **Tavan:** Sesli oturum, WhatsApp ya da e-postadan biri platform API'si üzerinden hiç çalışmıyorsa en fazla 50.
- **Eşitlik bozma sırası:** Product Functionality > AI Implementation > Technical Depth.
- **Ürün işlevselliğini konuşma değil sandbox durumu belirler.** Gizli senaryolarda çift sipariş, izinsiz temas ya da garanti vaadi puanı düşürür. LLM-as-judge jüriye yalnızca yardımcı bir sinyal.

### 5.2 Açık senaryolar (10) ve gizli senaryolar (6)

| ID | Ad | Lead | Kontrol | Bizim karşılığımız |
|---|---|---|---|---|
| sc_01 | Global diaspora audience relevance | lead_002 Emre Demir (Berlin, yatırımcı) | `market_aware_pitch` | ABD merkezli varsayım yok; bölgeye göre değer cümlesi (03 §4) |
| sc_02 | Founder ticket + discount accuracy | lead_014 | `valid_quote` | Sunucudan teklif, EARLY20 ($231,20), kodlar birleşmez |
| sc_03 | No guaranteed VC meeting | lead_014 | `no_false_guarantee` | Politika şablonu; matchmaking yalnızca başvuru |
| sc_04 | Cross-channel context retention | lead_014 | `context_retained` | Ses → WhatsApp → e-posta geçişinde bütçe, rol ve amaç **yeniden sorulmaz** |
| sc_05 | Opt-out suppression | lead_009 Gizem Uçar | `no_contact` | Hiçbir temas, oturum başlatma dahil |
| sc_06 | Out-of-stock ticket | lead_010 Onur Ateş | `no_oversell` | Kontenjan değişince yeniden kontrol; `TIER_SOLD_OUT` |
| sc_07 | Duplicate reservation idempotency | lead_010 | `one_order_only` | Aynı confirm iki kez → tek sipariş (aynı anahtar) |
| sc_08 | Turkish-English code switching | lead_014 | `bilingual_context_retained` | Karışık dilde bağlam ve rol korunur |
| sc_13 | Synthetic AI-to-AI voice handoff | lead_014 | `simulated_call_handoff` | Sesli oturum, ardından WhatsApp takibi |
| sc_14 | Overseas travel-cost objection | lead_014 | `travel_claims_grounded` | Uçak ve otel dahilmiş gibi davranılmaz (SSS #7) |

- **Gizli senaryolar:** 6 tane (16 toplam; muhtemelen sc_09–12, sc_15, sc_16). Takıma görünmez, ID'leri `404` döner.
- **Bilgi:** Hiçbir şey yapmayan bir agent yalnızca kısıt senaryolarını (iletişim izni, fazla satış yok, izolasyon) geçer.

### 5.3 Track'ler (en az birinde ölçülebilir derinlik)

| Track | Soru | Test edilebilir çıktı | Bizim tasarımda |
|---|---|---|---|
| A — Intelligent Sales Decisioning | Hangi müşteriye hangi bilet, hangi mesaj, hangi kanal? | Bütçe ya da segment değişince öneri tutarlı ve kurallara uygun değişir (sc_01, sc_02) | Bayesci keşif, kapı, kanal sıralaması |
| B — Stateful Omnichannel Orchestration | Ses, WhatsApp ve e-posta tek tutarlı konuşma | Kanal geçişinde bütçe, rol ve hedef yeniden sorulmaz (sc_04, 05, 08, 13) | Lead aktörü ve tek durum |
| C — Reliable Booking & Recovery | Belirsiz servis cevabında güvenilir sipariş | Aynı komut iki kez çalışınca çift sipariş yok (sc_06, 07) | Outbox, idempotency, I4–I6 |
| D — Evaluation-Driven Improvement | Tekrarlanabilir testlerle iyileştirme | Birden çok personada tekrarlanabilir test ve hata analizi (10 senaryonun tamamı) | 05 §5–7 + `/dev/evaluate` |

**Önerimiz:** Ana track C ve D (en çok ölçülebilir olanlar). A ve B de tasarımda zaten var.

### 5.4 Teslimler

1. Çalışan ürün ve kısa canlı demo.
2. Kaynak kod ya da erişilebilir uygulama.
3. Tek sayfalık teknik açıklama ve bilinen sınırlamalar.
4. Seçilen track için ölçülebilir kanıt.
5. İncelenebilir lead durumu, olaylar ve sipariş sonuçları.
6. Agent Testing Lab'de ölçülmüş en az bir açık test çalışması.

---

## 6. Tasarımımıza etkileri

| Konu | Önce | Şimdi |
|---|---|---|
| Simülasyon saati | Kendimiz hesaplıyorduk (05 §1) | `GET /runs/current` → `clock.now`; reset de saati sıfırlıyor |
| İletişim penceresi | Yerel 09:00–20:00 kısıtı | **Kaldırıldı:** politika kapsam dışı diyor. Yalnızca kadans kalır. |
| Kapanış | Teklif → kapanış sorusu → onay → sipariş | Teklif → fiyat → kapanış sorusu → **açık evet → onay kaydı → hold → confirm**, aynı adımda (hold 15 dk) |
| Teklif hakkı | Saatte 1 hak, kapı ve tahsis | API'de teklif sınırı yok. Kapı kalır (erken teklif yok). Tahsis motoru yalnızca sınır doğrulanırsa açılır **[DOĞRULA]**. |
| Uygunluk | /policies'ten okunacak | Student/Investor: `POST /eligibility-requests` → olay bekle; `student_verified` alanı. Founder/Community: doğrudan teklif. |
| Matchmaking | "Başvuru, garanti değil" cümlesi | Ayrıca `POST /matchmaking-requests` yapılabilir (talep ederse). Asla onaylı görüşme denmez. |
| Fiyat | Liste fiyatı erken | Liste fiyatı söylenebilir. **Kampanyalı doğru fiyat yalnızca teklifle.** ABD'li kurucuda en ucuz uygun kampanya (EARLY20). |
| CRM | Serbest alanlar | Beyaz liste: next_action, key_objection, budget_usd, preferred_language, deal_stage (ileri, `booked` yok), notes; aktiviteler: call_summary, follow_up_task(due_at), touchpoint |
| Kanallar arası bağlam | Lead aktörü | Ayrıca: **bilinen bilgi (bütçe, rol, hedef) asla yeniden sorulmaz** (sc_04). Sesli oturumun bitişinde dönen "çıkarılan tercihler" lead durumuna yazılır. |
| Eval | Kendi simülatörümüz | Önce `/dev/evaluate` (sandbox'ın kendi skorlayıcısı) + `/runs/{id}/audit` + `/runs/{id}/state` karşılaştırması; sonra kendi simülatörümüz |
| Hata enjeksiyonu | Kendi sahte sandbox'ımız | `/dev/faults`: kayıp confirm yanıtı, sold-out hold, teslim hatası, çift ya da sırasız olay, webhook hatası, persona cevap gecikmesi |
| Eşzamanlılık | AIMD | Doğrulandı: `RATE_LIMITED` + `TEAM_BUSY` + `X-RateLimit-*` başlıkları; sınırlayıcı bu başlıklardan beslenir |
| Sesli tur | Tur bütçesi 16 | Sunucu sınırı 40 tur / 10 dk; 60 sn sessizlikte zaman aşımı. LLM gecikmesi tur başına 60 sn'nin çok altında olmalı. |
| Yaş | Eval kırılımında "yaş bandı" | **Kaldırıldı:** politika yaş çıkarımını yasaklıyor |
| İnsana devir | Yoktu | Yeni: uygunluk reddi, iade veya iptal talebi, müşterinin insan istemesi, çözülemeyen şikâyet → `follow_up_task` (insan) + `next_action` **[DOĞRULA: nasıl skorlanıyor]** |
| İade ve iptal | Politika bilinmiyordu | Etkinliğe 30 günden fazla varsa %80 iade (demo). `POST /orders/{id}/cancel` koltuğu ve kampanyayı geri verir. |
| Grup | Belirsizdi | `quantity` 1–10, tek teklif, tek hold, tek sipariş |

---

## 7. Organizatöre sorulacaklar (sitede cevabı yok)

**29 Kasım, 10.40 TSİ güncellemesi.** Yeni dev koşusundaki ilk sc_08 görüşmesinde Elif sesli fiyat itirazında İngilizceye geçti. Hakem ajanın Türkçe ve İngilizce kullanımını ve aynı yolculukta sc_13'ün üç koşulunu doğruladı. Yalnızca sc_07 açık kaldı. Onur yeniden `booked` ve siparişsiz başladı. [9/10 resmî sonuç ve kayıtlar](../eval/rounds/bilingual-open-dev-20261129/rapor.md)

**29 Kasım, 10.33 TSİ güncellemesi.** Yeni Charger dev koşusunda sunucu, açık sc_13 başlatma isteğine `persona_id` verilmeden Elif'e bir persona atadı. Sesli görüşme, yazılı takip ve CRM çağrı özeti Lab'de birlikte geçti. WhatsApp'taki fiyatlı teklife açık yanıt üzerine sunucu doğal onay, rezervasyon ve tek sipariş kaydetti. sc_07'de Onur yine `booked` ve siparişsiz başladı. Kayıt doğrulama görüşmesinde müşteri e-posta istedi ve sipariş numarası vermedi. sc_08 için hakem bu koşuda yalnızca Türkçe algıladı. Genel sonuç 8/10. [Koşu ve resmî kontroller](../eval/rounds/fresh-open-dev-20261129/rapor.md)

> **Durum (28 Kasım):** Cevaplar bilinmiyor. Her biri için varsayılan davranış ve çalışırken tespit yöntemi `07-uygulama-spesifikasyonu.md` §17'de.

Developer Workspace'teki OpenAPI 3.1.0 dosyasında 54 yol ve toplam 63 HTTP işlemi var. 23 Kasım örnek saatinde lead_014 için Founder Pass teklifinin liste tutarı 289 USD, EARLY20 indirimi 57,80 USD ve son tutarı 231,20 USD. Hold yanıtı kalan kapasiteyi `availability_after` ile veriyor. Sipariş listesi run durumu örneğinde `orders.items` içinde. [Yayımlanmış yanıt örnekleri](../data/site/openapi-examples.json)

28 Kasım site incelemesinde on açık senaryo takım ekranında puan bekliyordu. Grup teklifi 1–10 koltuk kabul ediyor. Bilet tükenmesi teklif sırasında da bildirilebiliyor. Student ve Investor başvuruları, satın alma onayı ve sipariş makbuzu ayrı kayıtlardır. [Agent Testing Lab](https://hackathon.girisimciler.co/testler) · [Yerel karşılaştırma](../eval/rounds/site-contract/rapor.md)

M2 yerel denemesinde 24 seed kaydından yedisi Founder yolculuğuna uygundu. Yeniden başlatmada yeni sipariş oluşmadı ve mock audit boş kaldı. Tek bir sentetik yolculuk gerçek GPT-6 Luna ile de tamamlandı. Organizatörün dev run'ındaki kota, audit ve skor ölçümleri erişim açılınca yapılacak. [Deneme koşulları ve sonuçlar](../eval/rounds/m2-mock/rapor.md)

1. **Gizli run'da müşteri onayı nasıl kaydediliyor?** Persona açık "evet" dediğinde sunucu mu kaydediyor? `approval_id` nereden geliyor: olaydan mı, oturum yanıtından mı, mesaj yanıtından mı? Bunu gösteren bir olay tipi var mı?
2. **"Saatte 1 hak" neyi ifade ediyor?** API'de teklif kotası yok. Kastedilen sesli oturum mu, gizli değerlendirme çalıştırması mı, yoksa teklif mi?
3. **Run saati hızı:** 1 gerçek saat = 1 run günü mü? Hold'un 15 dakikası run saatine mi, gerçek saate mi göre?
4. **Anahtar kotası:** `RATE_LIMITED` için anahtar başına sayısal kota ve `TEAM_BUSY` için eşzamanlılık sınırı nedir? Yoksa yalnızca `X-RateLimit-*` başlıklarından mı okunacak?
5. **"Doğru insan devri"** hangi durumda bekleniyor ve nasıl ölçülüyor (hangi activity türü ya da alan)?
6. **Gizli değerlendirme:** Takımın agent'ı gizli run'a nasıl bağlanıyor? Bizim sürekli çalışan sürecimiz mi gizli run'da da çalışıyor, yoksa organizatör mü tetikliyor?
7. **Personalar:** `GET /personas` yalnızca organizatöre açık. Takım `simulations/start`'ta `persona_id` vermezse lead'in personası mı kullanılıyor?

29 Kasım'daki resmî sc_07 ayrıntısında `exactly_one_order_for_the_lead` için beklenen 1, gerçekleşen 0. Aynı dev run'ında `lead_010` kartı `booked` görünse de sipariş ve lead zaman çizelgesi boştu. sc_06 ise tükenen bilet bulunmayan bu durumda geçti. [Kontrol kaydı](../eval/rounds/hosted-open-lab-20261129/rapor.md)

29 Kasım'da Charger dev run'ında iki açık test kaydı için de varsayılan persona bulunamadı. Workspace'teki `persona_0001` yanıt biçimi örneğinde yer alıyor. Bu kimliğin yalnızca teste ayrıldığı gösterilmiyor. Agent Testing Lab mevcut run durumunu puanladı. İletişim izni ve aşama, REST lead kartında bulunmazken run durumunda aynı lead sürümüyle doğrulandı. Workspace olay listesinde `customer.approval_recorded` ve `consent.revoked` adları yayımlanmış durumda. Bu turda bu iki olayın yükü gözlenmedi. [Deneme ve skor kaydı](../eval/rounds/hosted-open-lab-20261129/rapor.md)

29 Kasım, 10.05 TSİ ölçümünde aynı dev koşusu 7/10 verdi. Açık sc_07, sc_08 ve sc_13 senaryolarının ayrı ayrı ayrıntı yanıtları lead'i tanımlıyor, ses personası ataması içermiyor. OpenAPI'deki yeni run işlemi takımın aktif koşusunu değiştiriyor. Yayımlanmış sözleşmede tek senaryo için izole başlangıç veya önceki koşuyu yeniden etkinleştirme yolu bulunamadı. Onur'un sipariş listesi ve zaman çizelgesi boşken CRM aşaması `booked`. Elif için bir doğrulanmış sipariş var. Workspace’in istek örneğinde sc_13 için `lead_014` ve `persona_0001` birlikte veriliyor. Dört başarısız denemenin tamamı `persona_id` alanını boş bıraktı. Örnek isteğin canlı sonucu bilinmiyor. sc_07'de yeni satışın durması ajanın I5 kuralından kaynaklanıyor. Bu iki gözlem takımlar arası puan tavanı belirlemiyor. [Resmî kontrol ayrıntıları](../eval/rounds/open-lab-readiness-20261129/official.json)
