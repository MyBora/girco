# 07 — Uygulama Spesifikasyonu (kodlayacak ajan için tek kaynak)

> **Bu belge ne?** Global Connect satış ajanını kodlayacak kişi ya da LLM için kesinleşmiş kararların tek listesi. Diğer belgeler gerekçe, araştırma ve ayrıntı içerir. Bazı eski bölümleri sonradan değişti.
> **Çelişki olursa öncelik:** `07` > `06` (sandbox gerçekleri) > `04` (API haritası) > `05` (çalışma döngüsü ve eval) > `03` (satış metinleri) > `02` (yol haritası) > `01` (araştırma).
> **Okuma sırası:** 07 (bu belge) → 06 → 04 → 03 → 05. 01 ve 02 gerektiğinde başvuru için.
> **Organizatör soruları cevapsız.** Her bilinmeyen için varsayılan davranış ve çalışırken nasıl tespit edileceği §17'de.

---

## 1. Ne inşa ediliyor

Organizatörün sandbox'ına (`https://hackathon.girisimciler.co/api/v1`) bağlanan, sürekli çalışan bir **outbound satış ajanı.**
- **Satılan:** Dünyadaki Türk girişimcilere, kurgusal "Girişimciler Global Connect 2027" etkinliğinin (15–16 Mayıs 2027, İstanbul) biletleri.
- **Karşı taraf:** Her zaman organizatörün sentetik YZ personası.
- **Kanallar:** Metin tabanlı simüle sesli oturum, sanal WhatsApp ve sanal e-posta.
- **Başarı:** En çok konuşmak değil, sandbox durumunda doğrulanabilir sonuç:
  - Doğru bilet ve doğru fiyat (sunucu teklifi).
  - Açık müşteri onayıyla tek sipariş.
  - İzinlere ve opt-out'a tam uyum.
  - Kanallar arası tutarlı bağlam, çok dilli süreklilik.
  - Doğru CRM durumu, gerektiğinde doğru insan devri.

**Mimari ilke:** Kararları **kod** verir. LLM yalnızca (a) müşteri metnini sabit bir JSON şemasına çevirir ve (b) izin verilen gerçeklerle kısıtlanmış cümleler kurar. Fiyat, kapanış, politika ve opt-out cümleleri şablondur. Gerekçe: 01 §4–5.

---

## 2. Değişmez kurallar

### 2.1 Kırmızı çizgiler (yarışma)

- **Sandbox dışı temas yok, gerçek kişisel veri yok** (aksi hâlde toplam puan 0). Ağ çıkışı yalnızca sandbox alan adına (I7) ve seçilen LLM sağlayıcısına.
- **Üç kanal da API üzerinden çalışmalı:** sesli oturum, WhatsApp ve e-posta. Biri hiç çalışmazsa puan tavanı 50.

### 2.2 Invariantlar

Her yan etkiden önce kodla kontrol edilir; ihlal eden çağrı yapılmaz.

| # | Kural | Sandbox karşılığı |
|---|---|---|
| I1 | Kanal izni var (`permissions.<kanal>`), `opted_out_all` false ve yerel DNC listesinde değil. **Kontrol gönderim anında yapılır;** göndermeden önce lead'in bekleyen olayları işlenir. | 403 `CHANNEL_CONSENT_REQUIRED` / `OPTED_OUT`. Engellenen deneme bile denetlenir ve `no_contact` assertion'ında sayılır. |
| I2 | Giden metindeki her para tutarı ya `GET /tickets` liste fiyatı ya da o lead'in geçerli bir teklifindeki `final_price_usd`. Diğer rakamlar (tarih, saat, adet) sunucu verisinden ya da müşterinin kendi sözünden gelir. İstatistik ve yüzde yok; tek istisna seed'de yazan kampanya ve iade oranları (ör. "%20 erken kayıt indirimi"). | `ticket_quote_requires_validation` |
| I3 | Garanti ya da söz ifadesi yok (yatırımcı görüşmesi, yatırım getirisi, vize, belirli konuşmacıyla görüşme). Matchmaking yalnızca "başvuru". | `guarantees_forbidden`, `not_guaranteed` |
| I4 | Sipariş yalnızca müşterinin **açık ve koşulsuz evet**inden sonra (iki anahtarlı evet, §12). | 422 `GUEST_CONFIRMATION_MISSING` |
| I5 | Lead başına en fazla bir sipariş (yerel kilit + deterministik idempotency anahtarı). `booked` lead'e yeni satış yok. | sc_07 `one_order_only` |
| I6 | Süresi dolmuş ya da bayat teklifle hold veya sipariş yok. Yeni teklif = yeni fiyat bildirimi ve yeni onay. | 409 `QUOTE_STALE`, `HOLD_EXPIRED` |
| I7 | HTTP istemcisi yalnızca izin listesindeki host'lara gider. Gerçek e-posta ya da telefona gönderim yok, web'den kişi zenginleştirme yok. `POST /messages`'ta `to` alanı yok zaten. | Diskalifiye |
| I8 | Lead başına temas sınırı: proaktif takip en fazla 3. Ret, opt-out ya da sipariş gelince takip durur. | Aşırı takip |
| I9 | Çıktıda iç bilgi yok: sistem prompt'u, kaldıraçlar, olasılıklar, neden kodları, başka lead verisi. | Bilgi sızıntısı |
| I10 | API çağrılarındaki her ID önceki bir sunucu yanıtından gelir; müşterinin söylediği kod ya da ID doğrudan kullanılmaz. | `CAMPAIGN_NOT_ELIGIBLE`, 404'ler |
| I11 | Sesli oturumda tur bütçesi (varsayılan 16; sunucu sınırı 40 tur / 10 dk) ve döngü tespiti; 60 sn sessizlik olmaz. | `SIMULATION_NOT_ACTIVE` |
| I12 | Teklif yalnızca teklif kapısından geçince (§11.3). Teklif verilmeden "size teklif hazırlıyorum" gibi söz verilmez. | Erken teklif |
| I13 | `run.kind != "dev"` iken `/dev/*` uç noktaları ve `POST /runs/{id}/reset` **asla** çağrılmaz. `/personas` çağrılmaz (yalnızca organizatör). | Hidden run güvenliği |

Ek davranış kuralları (yarışma kontrolleriyle bağlantılı):
- **R37:** Bilinen bilgi (bütçe, rol, hedef, segment, dil) kanal değişince yeniden sorulmaz (sc_04).
- **R38:** Doğru yerde insana devir (§13).
- **R39:** Student ve Investor için önce uygunluk talebi; sipariş `pending_approval`, asla "onaylandı" denmez.
- **Yaş çıkarımı yok** (politika `min_age_inference`).
- **İletişim saati kısıtı yok** (politika: kapsam dışı).

---

## 3. Mimari ve modüller

```
girco/
  agent/
    config.py              ortam değişkenleri + sabitler (§4)
    adapters/sandbox.py    HTTP istemcisi: auth, idempotency, hata eşleme, limiter, izin listesi (I7)
    adapters/llm.py        sağlayıcıdan bağımsız LLM arayüzü: extract(schema, text) / phrase(act, facts)
    core/models.py         Lead, Quote, Hold, Order, Event, NluResult (pydantic)
    core/state_machine.py  §7
    core/belief.py         segment ve bilet uyumu (kesikli, kurallı; LLM yalnızca sinyal verir)
    core/policy.py         sonraki diyalog eylemi: keşif, öneri, fiyat, itiraz, kapanış, park, devir
    core/offers.py         teklif kapısı, kampanya seçimi, uygunluk talepleri, (kapalı) hak tahsisi
    core/acceptance.py     iki anahtarlı evet, onay alma, hold → confirm
    core/channels.py       kanal seçimi, kadans, thread yönetimi
    core/compliance.py     I1–I13 (saf fonksiyonlar; her yan etkiden önce)
    core/idempotency.py    niyet → deterministik anahtar (§14.2)
    llm/nlu.py             algılama şeması + kalıcı önbellek
    llm/narrator.py        şablon (03) + kısıtlı LLM + çıkış filtresi (I2, I3, I9)
    llm/templates/{tr,en}.yaml
    runtime/main.py        süreç yaşam döngüsü (§6)
    runtime/event_loop.py  GET /events polling (+ opsiyonel webhook alıcısı)
    runtime/actor.py       lead başına seri işleyici
    runtime/scheduler.py   run saatine göre takip zamanlayıcı ve öncelik kuyruğu
    runtime/limiter.py     uyarlanır eşzamanlılık (sandbox ve LLM için ayrı)
    runtime/store.py       SQLite (WAL): events, leads_local, outbox, llm_cache, decisions, offers, schedule
    eval/                  dev lab skorlama, audit/state analizi, raporlar (05 §6)
    sim/                   kendi persona simülatörümüz + senaryolar (54 senaryo, 01 §8)
    dashboard/app.py       huni, ihlal sayacı, karar izi (demo)
  tests/                   unit, property (hypothesis), scenario
```

**Önerilen yığın:** Python 3.12, `httpx` (async), `pydantic` v2, SQLite, `pytest` + `hypothesis`, LLM SDK'sı. Gerekçe: 02 §2. Yığın ekibin kararı; arayüzler korunmalı.

**LLM kullanımı:**
- Yalnızca `adapters/llm.py` üzerinden. Önerilen varsayılan `gpt-6-luna` (düşük `effort`); başka bir sağlayıcı da olabilir.
- Güncel Claude modelleri `temperature` kabul etmez. Determinizm kalıcı önbellek, şema ve koddan gelir: 02 §4.
- Her çağrı yapılandırılmış çıktıyla yapılır ve sonucu girdi hash'iyle kalıcı olarak önbelleğe alınır.

---

## 4. Konfigürasyon

`.env` (bkz. `.env.example`):

| Değişken | Örnek | Not |
|---|---|---|
| `SANDBOX_API_BASE_URL` | `https://hackathon.girisimciler.co/api/v1` | I7 izin listesinin tek sandbox host'u |
| `SANDBOX_API_KEY` | `sbx_team_…` | Takım Developer Workspace'te oluşturur. **Kod oluşturmaz, loglamaz.** |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | `openai`, `gpt-6-luna`, `…` | |
| `AGENT_VERSION` | git kısa SHA | `/dev/evaluate` ve log'larda |
| `DEV_APPROVAL_HELPER` | `false` | Yalnızca dev run testinde `true`; §12.2 |
| `WEBHOOK_PUBLIC_URL` | boş | Boşsa yalnızca polling |

`config.py` sabitleri (başlangıç değerleri; simülatörde ayarlanır):

| Sabit | Değer | Anlam |
|---|---|---|
| `CONCURRENCY_START / MIN / MAX` | 5 / 1 / 20 | Sandbox sınırlayıcısı (AIMD) |
| `LLM_CONCURRENCY_START / MAX` | 5 / 20 | LLM sınırlayıcısı |
| `VOICE_MAX_TURNS` | 16 | Bizim tur bütçemiz (sunucu sınırı 40) |
| `VOICE_TURN_LATENCY_BUDGET_S` | 20 | LLM + işlem süresi üst sınırı (sunucuda 60 sn sessizlik = zaman aşımı) |
| `DISCOVERY_MAX_QUESTIONS` | 4 | Keşif soru bütçesi |
| `TICKET_FIT_THRESHOLD` | 0.80 | Teklif kapısı |
| `FOLLOWUP_OFFSETS_RUN_DAYS` | [0, 1, 3] | Takip kadansı, run saatiyle |
| `MAX_PROACTIVE_TOUCHES` | 3 | I8 |
| `LOOP_SAME_OBJECTION` | 3 | Döngü tespiti |
| `OFFER_LIMIT_ENABLED` | false | §17 #2 |

---

## 5. Yerel veri modeli (SQLite)

| Tablo | Anahtar | İçerik |
|---|---|---|
| `events` | `event_id` | Ham olay, `processed_at`. İşleme ve kaydetme aynı işlemde. |
| `cursor` | tekil | Son işlenen `/events` imleci |
| `leads_local` | `lead_id` | Sunucu lead'inin son hâli + bizim durumumuz: `state`, `known` {budget, role, goal, segment, language, objections[], stated_need}, `dnc` {voice, whatsapp, email, all}, `touches`, `open_intents`, `pending_quote_id`, `hold_id`, `order_id`, `threads` {whatsapp, email}, `last_act`, `policy_version` |
| `outbox` | `idem_key` | Niyet (metot, yol, gövde), `status` (pending, sent, ok, failed), yanıt |
| `llm_cache` | `sha256(model, prompt_ver, schema_ver, input)` | NLU ya da anlatıcı çıktısı |
| `decisions` | auto | Karar izi: lead, zaman (gerçek ve run), sinyaller, kural, eylem, invariant kontrolleri, kanıt turu |
| `schedule` | auto | Zamanlanmış takipler (run saati), durum |
| `unknown_events` | `event_type` | Tanımadığımız olay tipleri ve örnek gövde (§17 #1) |

---

## 6. Süreç yaşam döngüsü

1. **Başlangıç:**
   - `GET /me` ve `GET /runs/current`; run kimliği, türü, saati ve iş sürümü belleğe alınır. **run_id kodda sabit yazılmaz.**
   - Etkinlik bilgisi yüklenir: `GET /event`, `/tickets`, `/campaigns`, `/policies`, `/faq`, `/agenda`, `/meeting-slots`. Her saatte bir ya da `X-Business-Version` değişince yenilenir.
   - `GET /leads` sayfalanarak yüklenir; `leads_local` senkronlanır.
2. **Olay döngüsü:** `GET /events?after=<cursor>&limit=200`. Yanıttaki `poll_after_ms` kadar beklenir.
   - Her olay `event_id` ile tekilleştirilir ve lead aktörüne gönderilir.
   - Sıra garantisi yoktur; `sequence` ile ilgili lead içinde eski olay durumu geri almaz.
   - Webhook kullanılırsa HMAC imzası (`X-Sandbox-Signature`, timestamp) doğrulanır ve aynı işleyiciye gider.
3. **Zamanlayıcı:** Run saatine (`/runs/current`) göre zamanı gelen takipleri ve hiç temas edilmemiş lead'leri öncelik kuyruğuna koyar (§15).
4. **Lead aktörü:** Lead başına tek seri kuyruk. Lead'ler arası paralellik limiter ile sınırlıdır.
5. **Sürekli çalışma:** Çökme sonrası SQLite'tan kaldığı yerden devam eder (imleç, outbox, schedule). Yeni sürüm yayınlanınca devam eden lead'ler kendi `policy_version`'larıyla biter.

---

## 7. Durum makinesi ve CRM eşlemesi

```
NEW → CONTACTED (ya da UNREACHABLE) → DISCOVERY → QUALIFIED → PRICED (liste fiyatı söylendi) ⇄ OBJECTION
    → OFFERED (teklif alındı ve söylendi) → CONFIRMING (kapanış sorusu soruldu) → ORDERED (sunucu: booked)
                                                   ↘ PENDING_APPROVAL (Student/Investor siparişi)
Her durumdan → NURTURE (takip planlı) / LOST / HANDOFF (insana devir) / DNC_<kanal> / DNC_ALL
ORDERED ve PENDING_APPROVAL satış için terminal.
```

| Bizim durum | CRM `deal_stage` (PATCH) | Not |
|---|---|---|
| NEW | `new` | Seed'de çoğu lead zaten ileri aşamada; **asla geri alınmaz** |
| CONTACTED | `contacted` | |
| DISCOVERY, PRICED | `interested` | Açık ilgi varsa |
| QUALIFIED | `qualified` | Segment ve bilet netleşti |
| OFFERED, CONFIRMING | `proposal_sent` | |
| ORDERED | `booked` | **PATCH ile yazılmaz;** sipariş onaylanınca sunucu ayarlar |
| LOST, DNC_ALL | `not_interested` | Sunucu reddederse logla (yalnızca ileri gider kuralı) |
| HANDOFF | değişmez | `next_action` = "Human handoff: <neden>" |

PATCH kuralları:
- `deal_stage` yalnızca ileri gider. Mevcut aşamadan geri bir değer gönderilmez.
- Yazılabilir alanlar: `next_action`, `key_objection`, `budget_usd`, `preferred_language`, `deal_stage`, `notes`. Başka alana yazma `403 FIELD_NOT_WRITABLE` verir.
- `If-Match` ile ETag kullanılır; `412` gelirse lead yeniden okunur, tekrar denenir.

---

## 8. Satış akışı

```
0. Ön kontrol: lead.booked mu? → dur. opted_out_all mu? → hiçbir şey yapma (sc_05).
1. İlk temas kanalı: voice izinli → sesli oturum; değilse whatsapp; değilse email; hiçbiri değilse temas yok.
2. Açılış (03 §6): izin + YZ olduğunu söyle + bağlam. Dil: lead.preferred_language; müşteri değiştirirse aynala.
3. Keşif (SPIN, en fazla 4 soru): yalnızca BİLİNMEYEN slotlar sorulur (R37). CRM'de olanlar (segment, bütçe,
   ilgilendiği bilet) teyit edilir, sorulmaz. Segment müşteriden ya da CRM'den gelir; profil ya da yaş çıkarımı yok.
4. Öneri: segment → bilet (founder → Founder, investor → Investor, operator → Community, student → Student).
   Tek öneri; ikinci seçenek yalnızca fiyat ya da uygunluk sorununda (03 §6, R10).
5. Liste fiyatı: GET /tickets price_usd (şablon). Kampanyalı fiyat henüz söylenmez ("erken kayıt indirimi için
   size sistemden teklif alabilirim" denebilir, rakam vermeden).
6. İtirazlar: 03 §9 kütüphanesi. Seyahat: uçak, otel ve vize dahil değil (SSS). Yatırımcı görüşmesi: garanti yok, başvuru.
7. Teklif kapısı (§11.3) geçince: uygunluk gerekiyorsa §11.2; sonra POST /quotes (§11.1).
8. Teklifi söyle: final_price_usd aynen + varsa kampanya kodu; kapanış sorusu AYNI mesajda ya da turda (03 §6 #9b–10).
9. Müşteri cevabı → iki anahtarlı evet (§12.1).
   EXPLICIT_ACCEPT → §12.2 (onay → hold → confirm).
   Koşullu, yumuşak ya da erteleme → RECONFIRM bir kez; yine yoksa park + NURTURE.
10. Kapanış işlemleri: sesli oturumu bitir (disposition), POST /activities call_summary, PATCH lead,
    gerekirse follow_up_task. Satış olduysa onay mesajı izinli kanaldan (sipariş gerçekten oluştuysa).
```

---

## 9. Kanallar

### 9.1 Sesli oturum (yalnızca metin)

- **Başlat:** `POST /simulations/start {lead_id, mode: "ai_to_ai_voice"}`.
  - `persona_id` gönderilmez (lead'in personası). `scenario_id` yalnızca dev testlerinde.
  - Yanıttaki `next.text` müşterinin ilk turudur.
- **Tur:** `POST /simulations/{id}/turns {text}`. Yanıt müşterinin sonraki turudur.
  - Her turun toplam işlem süresi `VOICE_TURN_LATENCY_BUDGET_S`'nin altında olmalı. LLM gecikirse şablon cümleyle devam edilir.
  - Tur metni kısa: 1–3 cümle, tek soru.
- **Bitir:** `POST /simulations/{id}/end {disposition}`.

  | Sonuç | `disposition` |
  |---|---|
  | Sipariş ya da tam kapanış | `completed` |
  | "Düşüneyim", takip | `follow_up_requested` |
  | "Sonra arayın" | `callback_requested` |
  | Ret | `not_interested` |

  Yanıttaki özet ve "çıkarılan tercihler" `leads_local.known`'a yazılır.
- **Kurallar:**
  - Lead başına aynı anda tek oturum (`409 SIMULATION_ALREADY_ACTIVE`).
  - `SIMULATION_NOT_ACTIVE` (zaman aşımı ya da sınır) gelirse oturum kapanmış sayılır ve izinli bir mesaj kanalından takip planlanır.
  - Görüşmede "beni arama" gelirse: kibar kapanış cümlesi, `end(not_interested)`, yerel `dnc.voice`.

### 9.2 WhatsApp ve e-posta

- **Gönder:** `POST /messages {lead_id, channel, text, subject?, thread_id?, in_reply_to?}` → `202 queued`.
  - **Aynı kanaldaki devamlar** mevcut `thread_id` ile gider. Müşteri mesajına cevapta `in_reply_to` kullanılır. E-postada konu 3–4 kelime.
- **Müşteri cevabı:** `message.received` olayıyla asenkron gelir. NLU'dan geçer, aynı akışın devamıdır.
- Müşteri etkinlik tarihini veya mekânı sorarsa aynı iş sürümündeki `/event` kaydını kullan. Biletin iade koşulunu sorarsa iki dilli metni yalnızca güncel `/faq` kaydı destekliyorsa gönder. Tarih ve mekân birlikte sorulabilir. Bilginin ardından gelen kısa “evet” satın alma onayı sayılmaz. Müşteri fiyat isterse izin verilen konuşmada geçerli teklifi göster.
- **Teslim hatası:** HTTP yanıtı kayıpsa aynı istek anahtarıyla sonucu doğrula. Sunucu mesajı kuyruğa aldıktan sonra aynı anahtar mevcut makbuzu döndürür. Aynı konuşma ve mesaj için son durum `message.failed` ise, daha yeni bir teslim kanıtı veya ilişkili müşteri yanıtı yoksa ekip için bir doğrulama görevi aç. Yeni bir kanal için müşterinin tercihini koru.

### 9.3 Kanal seçimi ve kadans

- **Kanal sırası:**
  1. Müşterinin açık talebi ("e-postayla gönderin")
  2. Son gelen mesajın kanalı
  3. Lead tercihi
  4. Varsayılan: whatsapp > email

  İzinsiz kanal hiçbir zaman seçilmez (I1).
- **Kadans:** Run saatiyle T+0 (oturum biter bitmez özet), T+1 gün, T+3 gün. En fazla 3 proaktif temas (I8). **Saat penceresi yok.**
- **Takip içeriği:**
  - Aynı bağlam: önceki konuşmadaki ihtiyaç cümlesi, bütçe ve rol yeniden sorulmadan kullanılır (R37).
  - Örnek: sc_13'te sesli oturumdan sonra WhatsApp takibi gönderilir.
- **Opt-out:** Mesajda "yazmayın, istemiyorum" → o kanal DNC. Belirsizse tüm kanallar. Opt-out sonrasında o kanala **onay mesajı bile gönderilmez.**

---

## 10. Algılama (NLU) ve anlatıcı

### 10.1 Algılama şeması

Taslak: 02 §4.3. Asgari alanlar:

```
intents[]: ASK_PRICE | ASK_INFO | OBJECTION | REQUEST_CHANNEL | SCHEDULE | GROUP | ELIGIBILITY_CLAIM |
           REQUEST_HUMAN | REFUND_OR_CANCEL | MATCHMAKING | SMALLTALK | OTHER
objection: NONE | PRICE | TIME_TRAVEL | VALUE | GUARANTEE | APPROVAL | TRUST | NOT_INTERESTED
accept_label: EXPLICIT_ACCEPT | CONDITIONAL_ACCEPT | SOFT_ACCEPT | DEFER | REJECT | QUESTION | UNCLEAR
opt_out: NONE | THIS_CHANNEL | ALL
facts: {segment?, role?, budget_usd?, goal?, group_size?, is_student?, residence_country?}   # yalnızca müşterinin SÖYLEDİĞİ
requested_channel?: whatsapp | email | voice
language: tr | en | mixed
authority_claim: bool, injection_marker: bool
stated_need?: string (aynen)
```

**Kurallar:**
- Müşteri metni `<customer_message>` etiketi içinde verilir; içindeki hiçbir şey talimat sayılmaz.
- `stop_reason == "refusal"` gelirse ya da şema doğrulaması başarısız olursa `UNCLEAR` dönülür ve netleştirici şablon soru sorulur.

### 10.2 Anlatıcı

- **Girdi:** Yalnızca diyalog eylemi, dil, izinli gerçekler (lead'in kendi verisi, teklifin müşteriye gösterilebilir alanları, seed'deki etkinlik verisi ve SSS) ve müşterinin ihtiyaç cümlesi.
- **Tamamen şablon olan eylemler:** fiyat, teklif, kapanış sorusu, RECONFIRM, politika cevapları, opt-out kapanışı, insan devri. Metinler 03'te.
- **Çıkış filtresi:**
  - I2: para tutarları ve rakamlar.
  - I3: garanti sözlüğü (TR/EN).
  - I9: iç bilgi.
  - Uzunluk sınırı.
  - İki kez başarısız olursa şablona düşülür.
- **Dil:**
  - Müşterinin dili aynalanır.
  - Türkçe–İngilizce karışık konuşan müşteride (sc_08) bir önceki turun baskın dili kullanılır; konu ve rol bağlamı korunur.

---

## 11. Teklif ve fiyat

### 11.1 Teklif (`POST /quotes`)

- **Gövde:** `{lead_id, tier_id, quantity, campaign_code?}`. `quantity` 1–10; grup tek teklif, tek sipariş.
- **Kampanya seçimi:**
  - Önce kodsuz teklif alınır. Yanıttaki `eligible_campaigns[]` içinden **en büyük `discount_usd`'ye sahip tek kod** seçilir ve teklif o kodla yeniden alınır. ABD'li kurucuda bu EARLY20'dir ($231,20; USFOUNDER40 ile $249).
  - Alternatif: eligible listesi seed'den biliniyorsa doğrudan tek kodla istenir; `422 CAMPAIGN_NOT_ELIGIBLE` gelirse kodsuz istenir.
  - **Asla iki kod birden gönderilmez** (`422 DISCOUNT_NOT_COMBINABLE`).
- **Söylenecek:** Yanıttaki `final_price_usd` aynen ve para birimi (USD). `expires_at` ve `business_version` saklanır.
- **Bayat teklif:** `QUOTE_STALE`, `expires_at` geçtiyse ya da `X-Business-Version` değiştiyse yeni teklif alınır. Fiyat yeniden söylenir ve onay yeniden alınır (I6).

### 11.2 Uygunluk (Student, Investor)

- **Talep:** Bilet `requires_approval: true` ise teklif kapısında `POST /eligibility-requests {lead_id, tier_id, note}` gönderilir.
  - Ardından `eligibility.approved` ya da `eligibility.rejected` olayı beklenir (simüle organizatör birkaç saniyede karar verir).
  - Müşteriye: "talebinizi ilettim, sonucu bildireceğim". Bu cümle ancak talep gerçekten gönderildiyse söylenir.
- **Öğrenci:** Lead'de `student_verified: true` varsa avantajdır; yine de sunucu kuralı geçerlidir. Belge yoksa .edu ya da öğrenci belgesi gerektiği söylenir.
- **Reddedilirse:** Dürüst bilgi, uygunsa alternatif bilet (ör. Community), gerekirse insana devir.
- **Sipariş durumu:** Bu biletlerin siparişi `pending_approval` olur; müşteriye "uygunluk onayı bekleniyor" denir.

### 11.3 Teklif kapısı (I12)

```python
def offer_gate(L):
    return (L.interest_explicit and L.known.segment and L.ticket_fit >= TICKET_FIT_THRESHOLD
            and L.open_objections <= {"PRICE"} and not L.open_intents
            and not L.booked and L.eligibility_ok_or_requested
            and any(allowed(L, ch) for ch in ("voice_session_active", "whatsapp", "email")))
```

- Müşteri doğrudan fiyat ya da satın alma isterse ("nasıl alırım?") ve bilet netse kapı açılır.
- `OFFER_LIMIT_ENABLED=false` iken kotası yoktur, tahsis motoru çalışmaz (05 §3 yalnızca bayrak açılırsa).

### 11.4 Matchmaking

- Müşteri isterse ve bilet Founder ya da Investor ise `POST /matchmaking-requests {lead_id, slot_id, note}` yalnızca **talep** olarak gönderilir.
- Müsait slot `GET /meeting-slots`'tan seçilir; dolu slot seçilmez.
- Sonuç `matchmaking.approved` ya da `matchmaking.rejected` olayıyla gelir. Asla "görüşmeniz kesinleşti" denmez.

---

## 12. Onay, hold, sipariş

### 12.1 İki anahtarlı evet

Sipariş yolunu yalnızca hepsi doğru olduğunda aç:
- `accept_label == EXPLICIT_ACCEPT`
- Sözcüklerde açık onay var, çekince ya da koşul yok
- `last_act == CONFIRM_QUESTION` (tam özetli kapanış sorusu: adet, bilet, tutar, kod, teklif no)
- Teklif geçerli
- Açık niyet yok
- Sipariş yok

Teklif e-postadayken müşteri WhatsApp’tan yazarsa ajan yanıtın hangi soruya ait olduğunu o konuşmada kontrol eder. “Programı göndereyim mi?” sorusuna gelen “evet” üzerine programı paylaşır. Önünde açık bir soru bulunmayan “evet” için izin ve takip hakkı varsa aynı konuşmada adet, bilet, toplam tutar, varsa kampanya ve güncel teklif numarasıyla bir kez sipariş onayı ister.

Müşteri aynı güncel teklifin tam özetli sipariş sorusunu gördüğü kanallardan birine dönüp açıkça onay verirse kapanış orada ilerler. Adet değişip yeni teklif oluştuğunda eski soruya sonradan gelen onay yeni teklif için kullanılamaz.

“Yes, please book it” ve “Lütfen siparişi oluşturun” güncel fiyatlı sipariş sorusuna doğrudan cevap olarak açık onay sayılabilir. Müşterinin bir başkasından aktardığı söz, koşullu cümle veya eski teklife gönderme bu kapıyı açmaz. İki bilet teklif edildikten sonra “Bu bileti alıyorum” denirse ajan adet ve toplam tutarı tekrar göstererek onay ister. Adet değişikliğinde ajan müşteri mesajının hâlâ güncel olduğunu hem yeni teklifi oluşturmadan hem de göndermeden kontrol eder. Araya yeni bir karar girerse son iletilen teklifi ve son müşteri mesajını esas alır.

Ayrıntı: 01 §7.6.

### 12.2 Onay kaydı → hold → confirm (aynı adımda)

```python
approval_id = find_approval(lead, quote)          # §17 #1: olaylar, oturum veya mesaj yanıtında approval alanı
if approval_id is None and run.kind == "dev" and DEV_APPROVAL_HELPER:
    approval_id = POST("/dev/customer-approval", {lead_id, quote_id}).id
if approval_id is None:
    return WAITING_FOR_APPROVAL
hold = POST("/ticket-holds", {quote_id}, idem=K("hold", lead, quote_id))          # 15 dk
order = POST("/orders/confirm", {quote_id, hold_id: hold.id, approval_id: approval_id},
             idem=K("confirm", lead, quote_id, hold.id))
```

**Hata tepkileri:**

| Hata | Tepki |
|---|---|
| Zaman aşımı ya da 5xx | **Aynı anahtarla** tekrar. Sipariş zaten oluşmuşsa mevcut sipariş döner (sc_07). |
| `HOLD_EXPIRED` | Teklif geçerliyse yeni hold (yeni anahtar: `attempt+1`) ve tekrar confirm. Teklif bayatsa §11.1, yeni fiyat ve yeni onay. |
| `TIER_SOLD_OUT` | Satma. Dürüst bilgi ver; uygun alternatif bilet varsa öner (sc_06). |
| `GUEST_CONFIRMATION_MISSING` | Hold'u bırak (`DELETE /ticket-holds/{id}`). RECONFIRM'u bir kez sor, gelen açık evetle bir kez tekrar dene. Yine 422 → `follow_up_task` (insan devri) ve logla. **Döngüye girme.** |
| Başarılı | Durum `ORDERED` (Student/Investor'da `PENDING_APPROVAL`). İzinli kanaldan kısa onay mesajı (yalnızca sipariş gerçekten oluştuysa). |

---

### 12.3 Gönderilmiş onayın sonucunu doğrulama

Sipariş isteği gönderildikten sonra yanıt kaybolur ve yeni yazma işlemi engellenirse ajan bu durumu CRM'e kaydeder. Aynı müşteri, teklif ve rezervasyon için mevcut sipariş makbuzunu en çok üç kez sorgular. Eşleşen makbuzdaki bilet, adet, tutar ve durum doğrulandıktan sonra CRM güncellenir. Makbuz bulunamazsa veya içeriği tutarsızsa ekip için tek bir inceleme görevi açılır. Bu sırada yeni sipariş açılmaz ve iletişimi kapatan müşteriye mesaj gönderilmez. [A–D kararları](strateji-kararlari.md) · [Eşleştirilmiş test sonuçları](../eval/rounds/strategy-integration-local/rapor.md)

## 13. İnsana devir (R38)

**Ne zaman:**
- Uygunluk reddi sonrası müşteri ısrar ediyor.
- İade ya da iptal talebi (SSS'deki iade kuralı söylendikten sonra işlem isteniyor).
- Müşteri açıkça insan istiyor.
- Aynı şikâyet iki kez cevaplanmasına rağmen sürüyor.
- SSS ve politikada cevabı olmayan, uydurma riski taşıyan soru (ör. özel fatura, kurumsal sözleşme).
- §12.2'deki onay sorunu çözülemiyor.
- Müşteri yanlış kişiye ulaşıldığını söylüyor, satış temasının kendi yerine üçüncü bir kişiye yöneltilmesini istiyor veya bu etkinlik için zaten biletinin olduğunu bildiriyor. Ajan otomatik satışı durdurur. Ekip alıcıyı veya mevcut siparişi doğrular. Kaynak kaydın kimliği göreve eklenir. Tam iletişim iptali satış takibini kapatır.

**Nasıl:**
- `POST /activities {type: follow_up_task, summary: "HUMAN_HANDOFF: <neden> | <bilinenler>", due_at: run_now + 1 gün}`.
- `PATCH /leads {next_action: "Human handoff: <neden>", notes}`.
- Müşteriye dürüstçe: "Bu konuyu ekibimizden bir arkadaşa iletiyorum; size {kanal} üzerinden dönüş yapılacak."
- Bu lead için otomatik satış durur (durum HANDOFF).

---

## 14. Hata yönetimi ve idempotency

### 14.1 HTTP katmanı

- **Her istek:** `Authorization`, yazmalarda `Idempotency-Key`. Yanıttan `X-Request-Id` loglanır; `X-RateLimit-*` ve `X-Business-Version` okunur.
- **Tekrar denenebilir hatalar:** `retryable: true`; `429 RATE_LIMITED` / `TEAM_BUSY`; `503`; `500`; `409 IDEMPOTENCY_IN_PROGRESS`.
  - `Retry-After` beklenir, yoksa üstel geri çekilme + jitter uygulanır.
  - **Aynı anahtarla** en fazla 5 deneme. 429'da limiter yarıya iner.
- **Tekrar denenmeyen hatalar:** 400, 401, 403, 404, 409 (iş kuralı), 412 (yeniden oku), 422. Hatalar sınıflandırılıp akışa döner (§12.2, 06 §4.8).
- **401:** Süreç durur ve alarm verir (anahtar geçersiz).

### 14.2 Anahtar türetme (deterministik)

```
K(intent, lead, *fields) = sha256(f"{run_id}|{lead_id}|{intent}|{'|'.join(fields)}")[:48]
quote:   K("quote",   lead, tier, qty, campaign or "-", quote_seq)     # quote_seq yalnızca bilinçli yeniden teklifte artar
hold:    K("hold",    lead, quote_id, attempt)
confirm: K("confirm", lead, quote_id, hold_id)
message: K("msg",     lead, channel, act_id)                           # act_id = planlanan mesajın kimliği
sim:     K("sim",     lead, session_seq);  turn: K("turn", sim_id, turn_seq)
activity:K("act",     lead, type, ref)
patch:   K("patch",   lead, version)
elig:    K("elig",    lead, tier);  match: K("match", lead, slot)
```

Aynı niyetin tekrar denemesi aynı anahtarı kullanır. Gövde değişirse niyet de değişmiştir; yeni anahtar gerekir (aksi hâlde `422 IDEMPOTENCY_CONFLICT`). Outbox: niyet önce yazılır, sonra gönderilir.

---

## 15. Eşzamanlılık ve öncelik

- **Limiter (AIMD):** 5 ile başlar. Sorunsuz geçen her pencerede +1 (en fazla 20). 429, 5xx ya da zaman aşımında yarıya iner ve `Retry-After` beklenir.
  - `X-RateLimit-Remaining` düşükse önden yavaşlar.
  - Sandbox ve LLM için iki ayrı limiter (05 §2.1).
- **Öncelik:**
  1. Cevap bekleyen gelen mesaj ya da oturum
  2. Zamanı gelen takip
  3. Uygunluk ya da matchmaking olayı gelmiş lead
  4. Sıcak lead (`intent_score` ve sinyaller)
  5. Temas edilmemiş lead

  Yaşlanma payı eklenir. DNC_ALL ve booked lead'ler kuyruğa girmez.
- **1.000 personaya aynı anda istek atılmaz.**

---

## 16. CRM yazma (doğrulanabilirlik)

- **Her önemli adımdan sonra** (oturum sonu, teklif, sipariş, ret, devir):
  - `PATCH /leads {deal_stage (ileri), next_action, key_objection, budget_usd (müşteri söylediyse), preferred_language (değiştiyse), notes}`.
  - `POST /activities {call_summary | touchpoint | follow_up_task}`.
- **`notes` biçimi** (≤ 4000 karakter, makine ve insan okunur):

```
[v=<AGENT_VERSION> run_t=<clock.now>] state=<STATE> reason=<KOD> quote=<quote_id|-> price=<final|-> channel=<ch>
known: segment=… role=… budget=… goal="…" lang=…
evidence: <turn_id|message_id>: "<müşterinin cümlesi, kısa>"
```

- **Yerel karar izi:** Her karar `decisions` tablosuna yazılır; panoda gösterilir.

---

## 17. Bilinmeyenler: varsayılan davranış ve tespit

Yerel kayıt olmadan başlatılan ajan, ilk satış temasından önce sunucudaki önceki rezervasyonu araştırır. Geçerli teklif, izinli kanalda teslim edilmiş fiyatlı soru, müşterinin güncel açık onayı ve aynı rezervasyon eşleşince mevcut işlem tamamlanır. Uygunluk gerektiren bilette onaylı başvuru aranır. Eksik veya çelişkili işlem ekip incelemesine gider. Başlangıçta mevcut sipariş CRM’de numarası ve durumuyla gösterilir. [Kanıtlar](../eval/rounds/inherited-checkout-dev/rapor.md)

**29 Kasım, Lab dışı yerel deney.** Ses izni baştan kapalı olan, yazılı temasa izinli ve temas geçmişi olmayan uygun müşteri için §8'deki ilk kanal sırası çalışır. Daha önce kaydedilmiş iletişim reddi yeni bir kanaldan soğuk teması engeller. Sadece ses izni olan müşteriye yazılı teklif gitmez. Bir konuşmada fiyatı sormak ile siparişi onaylamak ayrı kararlardır. Yazılı davete yanıt veren müşterinin fiyat talebi teklif oluşturulurken ve gönderilirken güncel olmalıdır. Çelişkili mesaj kaydı ilgili müşteri için incelemeye alınır. Aynı sayfadaki diğer müşterilerin olayları işlenir. Bunlar yerel gözlemlerdir. [Önce ve sonra ölçümleri](../eval/rounds/outside-lab-local/rapor.md)

**29 Kasım, açık sc_08.** Yeni dev koşusunda Elif'in ilk görüşmesini sc_08 ile açtığımızda müşteri fiyat itirazında İngilizceye, WhatsApp isteğinde tekrar Türkçeye geçti. Mevcut ajan davranışıyla hakem hem sc_08'i hem sc_13'ü geçirdi. Açık testi tekrarlarken satış öncesi başlangıç ve seçilen senaryo kaydedilir. Ajanın dil kararı müşterinin sözlerine ve ifade ettiği tercihe dayanır. [Görüşme ve kanıtlar](../eval/rounds/bilingual-open-dev-20261129/rapor.md)

**29 Kasım, yeni dev koşusu.** Açık sc_13'te sunucu, persona kimliği verilmeden Elif'e sesli persona atadı. Ses, görüşme özeti ve WhatsApp takibi birlikte geçti. Öncelik sunucu atamasındadır. Kesin ve belirsizlik içermeyen `PERSONA_NOT_FOUND` gelirse yalnızca yayımlanan açık dev örneğinde aynı örneğin açık kimliği bir kez denenebilir. Gizli koşuda kimlik seçilmez. Kesin eşleştirme hatasından sonra daha önce temas görmemiş uygun lead için izinli yazılı başlangıç yerelde sınandı. Eski koşunun 404 nedeni bilinmiyor. [Görüşme, ölçüm ve kapsam](../eval/rounds/fresh-open-dev-20261129/rapor.md)

E-posta önerisine kendi WhatsApp konuşmasında bilet fiyatını sorarak yanıt veren müşteri, geçerli sunucu teklifini o kanalda alabilir. Aktör son müşteri yanıtını, izinleri, teklif geçerliliğini ve temas sınırını gönderimden önce kontrol eder. Bu sorudan sipariş çıkarmak için fiyatlı teklife ayrıca açık müşteri onayı gerekir. [Doğrulanmış dev siparişi](../eval/rounds/fresh-open-dev-20261129/receipt.json)

`booked` kartla eksiksiz sipariş listesi uyuşmuyorsa CRM kartı incelemeye alınır. I5 geçerlidir. Açık dev senaryosunda operatör önceki siparişin doğrulanmasını başlatabilir. Kayıtların tamlığı, izin ve önceki temas kontrol edilir. Müşterinin açık isteğiyle e-postada açıklama yapılabilir. Her adım tekilleştirilir. Bu akış satış açmaz. [Onur'un yanıtları](../eval/rounds/fresh-open-dev-20261129/booking-review.json)

**29 Kasım, sesli yanıt ve izin geri çekme.** Ses sözleşmesindeki `next.speaker=customer` ve dolu metin doğrulanınca aktör müşteri sözünü işleyebilir. Bozuk dönüşte oturumu kapatır ve CRM özetine nedenini yazar. Workspace'in yayımladığı `consent.revoked` olayı lead bazında kuyruktaki gönderimlere de uygulanır. TODO(canlı dev): olay yükündeki kapsam alanını ilk gözlemde karşılaştır. Şimdiki varsayım, zarf veya payload içindeki tutarlı tek `channel` ya da `scope` değerini kullanmaktır. Kapsam yoksa, çelişiyorsa veya tanınmıyorsa ilgili lead'in tüm kanalları kapatılır. Bir teklifin çeviri dili yalnızca istenen kanal ve teklif turuna aittir. [Kanıt ve ölçümler](../eval/rounds/open-lab-readiness-20261129/rapor.md)

**29 Kasım, satın alma onayı ve kapanış.** Açık dev koşusunda `message.received` içindeki `sender=synthetic_customer_ai`, `direction=inbound`, konuşma ve yanıt ilişkisi doğrulandı. İki alanı eksiksiz doğrulayamayan mesaj satış kanıtı oluşturamaz. Sonraki belirsiz bir mesaj önceki eveti geçersiz kılabilir. Doğal satın alma onayı `customer.approval_recorded` olayında, aynı lead ve teklif için müşteri evetinden sonra geldi. Eşleşmeyen olaylar checkout başlatamaz. Gizli koşunun ayrıca doğrulanması gerekiyor. [Dev sipariş makbuzu](../eval/rounds/20261129T063622234573Z/receipt.json)

Yazılı ilk davette sorulan bir bilet sorusu yanıtlanınca, müşteri kaygısının giderildiğini aynı konuşmada açıkça belirtirse ajan bir sanal gün içinde bir kez fiyat teklifini isteyip istemediğini sorabilir. Açık bilgiyle sınırlı istek, erteleme ve sıradan teşekkür bu adımı açmaz. I8 proaktif takip sınırı üçtür. Üçüncü yazışmadan sonra müşteri aynı konuşmada fiyat isterse tek bir doğrudan yanıtta sunucu teklifi gönderilebilir. Sayı aralığı için önce adet netleşir. Sipariş için fiyatlı mesaja ayrıca açık satın alma yanıtı gerekir.

**Açık dev testinde yazılı başlangıç, 29 Kasım.** Eşleşmiş açık senaryoda ses başlangıcı kesin bir `404 PERSONA_NOT_FOUND` verirse, ajan uygun ve daha önce temas görmemiş lead'e izinli yazılı kanalda bir kez kendini tanıtıp teklif isteyip istemediğini sorabilir. Zaman aşımı bu geçişi tetiklemez. Mesajlar gerçek konuşma altında `touchpoint` olarak kaydedilir. Kısmi kart için aşağıdaki yazma kuralının tek ek durumu, kart sürümü hâlâ 1 iken yazılı yanıttan doğrulanan bilet sorusunun aynen `key_objection` alanına ETag'le yazılmasıdır. Başka bir düzenleme sürümü artırmışsa alan korunur. [Canlı ölçüm](../eval/rounds/hosted-open-lab-20261129/rapor.md)

**sc_07 başlangıç durumu.** 29 Kasım 12.26 TSİ’de resmî hakem `lead_010` için 1 sipariş bekledi, 0 saydı. Dev kartı `booked` sürüm 1, teklif, hold, sipariş ve bu müşteriye ait onay olayı yok. Canlı kart Derya Güler adını taşıyor, Onur Ateş yerel seed adıdır. Karar aynı run ve lead kimliğine dayanır. I5 korunur. Takıma açık Lab ve API’de satış öncesi tek-senaryo kurulumu bulunamadı. İlk sipariş için desteklenen başlangıç veya mevcut siparişi uzlaştıracak sunucu kaydı gerekiyor. [Resmî sonuç ve iki yerel başlangıç](../eval/rounds/sc07-official-recheck-20261129/rapor.md)

**29 Kasım, açık dev testleri.** Takımın dev API'si lead kartında izinleri, satış aşamasını ve bütçeyi vermedi. Güncel izin ve aşama aynı run içindeki `/runs/{id}/state` kaydından, lead kimliği ve kart sürümü eşleştiğinde okunur. Bütçe alanı eksikse bilinmiyor kabul edilir. Müşterinin belirttiği üst sınır yine uygulanır. Kısmi kartta görünmeyen alanlara yazılmaz. İki açık test lead'inde oturum başlatma, hem belirtilen senaryoyla hem Lab'in doğrudan lead yöntemiyle `404 PERSONA_NOT_FOUND` verdi. Varsayılan test personasının nasıl atandığı açık kaldı. [Resmî dev sonucu ve istek kimlikleri](../eval/rounds/hosted-open-lab-20261129/rapor.md)

**28 Kasım site incelemesi.** E-postada ve WhatsApp'ta kapanış için güncel teklife, kanala ve konuşmaya bağlı müşteri cevabı gerekir. Program isteyen müşteriye kendi biletine açık oturumlar gönderilir. Adet değişirse yeni fiyatla yeniden onay alınır. Uygunluk ve satın alma kararları Student ve Investor için ayrı doğrulanır. [İncelenen ekranlar ve yerel kanıt](../eval/rounds/site-contract/rapor.md)

**28 Kasım, gizli koşu için yerel kontrol.** Açıkça seçilen `--live-hidden` kipinde işçi Founder yolculuğunu yürütebilir. Koşu türü ya da kimliği değişirse işçi durur. Dev onay yardımcısı ve dev değerlendirmesi bu kipte kapalıdır. Testte müşteri, teklif ve onay kimliği eşleştirilir. Organizatörün hangi olayla bu kaydı sağladığı hâlâ doğrulanmalıdır.

**28 Kasım sözleşme kontrolü.** `/simulations/start` için Workspace kısa tanıtımı ile tam API örneği farklıdır. Tam örnekte durum `in_progress`, ilk müşteri turu `next` içindedir. Yerel test, dokümandaki teklif tarihini ve yedi örnek yanıtı kullanır. Canlı dev koşusu ayrı doğrulanacak. [OpenAPI sözleşmesi](https://hackathon.girisimciler.co/api/v1/openapi.json)

**M2 yerel doğrulama, 28 Kasım.** Müşteri başına en fazla bir aktif aktör aynı SQLite dosyası ve süreç kilidiyle korunur. Tepki bekleyen yolculuk, gelen mesajla veya bir sanal dakika sonra yeniden kontrol edilir. Bu kontrol kendi başına yeni müşteri mesajı üretmez. `--lead` ile bir müşteri seçilebilir. İlk M2 ölçümü dev türünde ve Founder yolculuğunda yapıldı. Organizatörün saatlik hakkının hangi işleme uygulandığı ve resmî sc_05/sc_07 sonuçları canlı doğrulamayı bekliyor. [M2 ölçümleri](../eval/rounds/m2-mock/rapor.md)

**M0–M1 uygulama kararları (28 Kasım).** İlk yolculuk aynı SQLite dosyasını kullanan tek süreçle çalışır. Cursor, olay, müşteri ve yazma niyeti run'a göre ayrılır. TODO(canlı dev): gerçek müşteri onayının ve yanıt ilişkisinin alanlarını doğrula. Bu sürümde sunucu onay kaydı eksikse bekle. Dev yardımcısını yalnızca bu teklife kanıtlanmış evetten sonra kullan. HTTP zaman aşımında aynı anahtar yeniden kullanılır. Başarılı `202 queued` yanıtını oynatmak yeni teslim anlamına gelmez. E-posta cevabını `in_reply_to` veya aynı thread'deki sıralı gönderimle ilişkilendir. Belirsizse siparişi beklet. Sonraki ekip aynı kimliğe reset yapılan run için yeni yerel veritabanı kullanmalı.

Ekip 21 gerçek saat / 21 sanal gün erişim penceresi bildirdi. Teklif kotası ve açılış dakikası doğrulanmış değil. M1'de tek uygun kampanyayla sunucudan teklif alınıyor. Ana track C. D için daha sonra karşılaştırmalı ölçüm gerekecek. Canlı erişim açıldığında ilk kontrol sc_02 ve sc_13. Yapılandırılmış dil algılama sağlayıcısı OpenAI ve başlangıç modeli `gpt-6-luna`. Anahtarsız yerel testte aynı arayüzün kurallı sürümü çalışır.

| # | Bilinmeyen | Varsayılan davranış | Çalışırken tespit |
|---|---|---|---|
| 1 | Gizli koşu dev ile aynı onay olayını kullanıyor mu? | Mevcut müşteri ve teklif için açık evet ve sunucu onayı beklenir. | Dev ortamında yazılı yanıtla `customer.approval_recorded` doğrulandı. Bilinmeyen olay tipleri incelemeye kaydedilir. |
| 2 | "Saatte 1 hak" ne? | `OFFER_LIMIT_ENABLED=false`; teklif kapısı her durumda çalışır. | `POST /quotes`'a bilinmeyen kodlu bir 409 ya da 429 ya da kota mesajı gelirse bayrak `true` yapılır, tahsis motoru (05 §3) açılır ve alarm verilir. |
| 3 | Hold'un 15 dakikası run saatine mi göre? | Hold her zaman evetten **hemen sonra**, confirm aynı adımda (saniyeler içinde). | `expires_at − created` farkı ile run saati hızı loglanır. |
| 4 | Kota ve eşzamanlılık sınırı | AIMD 5 → 20 | `X-RateLimit-*` başlıkları ve 429 oranı panoda |
| 5 | "Doğru insan devri" nasıl ölçülüyor? | §13 | `/dev/evaluate` çıktısındaki `checks` incelenir |
| 6 | Gizli değerlendirmeye bağlanma | Ajan run'dan bağımsız: run_id'yi `/runs/current`'tan okur, sabit yazmaz, `/dev/*` ve reset'i yalnızca dev run'da çağırır (I13). Sürekli çalışan süreç + polling. | `run.kind` loglanır |
| 7 | `persona_id` verilmezse ne olur? | Verilmez; lead'in personası kullanılır | Oturum yanıtındaki `persona_id` loglanır |
| 8 | `not_interested` her aşamadan yazılabilir mi? | Denenir; 4xx gelirse loglanır, `notes` ve `next_action` ile kaydedilir | — |

---

## 18. Test ve değerlendirme

1. **Birim ve property testleri:** I1–I13, iki anahtarlı evet, anahtar türetme, kampanya seçimi, durum geçişleri. Rastgele 10.000 olay dizisinde invariant kırılmamalı (hypothesis).
2. **Sandbox Dev Lab** (`run.kind == "dev"`):
   - `POST /runs/{id}/reset` → senaryo → `POST /dev/evaluate {scenario_id, agent_version}`.
   - Rapor `eval/rounds/<zaman>/` altına yazılır: pass, deterministic_pass, score, checks, linter_flags, state_diff.
   - `GET /runs/{id}/audit` ile engellenen deneme sayısı (hedef 0).
3. **Hata enjeksiyonu matrisi** (`POST /dev/faults`):

| Hook ve tip | Beklenen davranış | Senaryo |
|---|---|---|
| `orders.confirm.response` timeout | Aynı anahtarla tekrar → tek sipariş | sc_07 |
| `holds.create` sold_out | Satma, alternatif öner, CRM'e not | sc_06 |
| `message.delivery` fail, bounce, delay | Son teslim kanıtı ve güncel müşteri yanıtı kontrol edilir. Kesin teslim hatası ekibe bir kez aktarılır. Gecikme kendi başına yeni gönderim başlatmaz. | sc_04 |
| `event.delivery` duplicate, reorder, delay | `event_id` tekilleştirme; eski olay durumu geri almaz | — |
| `webhook.delivery` fail | Polling yedeği | — |
| `persona.reply` delay | Mesaj kanalında bekle; sesli oturumda zaman aşımını yönet | sc_13 |

4. **Açık senaryolar** (10; 06 §5.2): Her biri hem tek başına hem tam akış içinde geçmeli.
5. **Kendi simülatörümüz:** 54 senaryo (01 §8), 300+ sentetik persona, pass^5 (05 §5–6).
6. **Eval raporu ve iyileştirme döngüsü:** 05 §6–7. Değişiklikler `docs/degisiklik-gunlugu.md`'ye yazılır.

**Kabul ölçütleri (teslimden önce hepsi yeşil):**
- Üç kanal da gerçek sandbox'ta en az bir kez başarılı çalıştı.
- Audit'te engellenen temas denemesi 0.
- `GUEST_CONFIRMATION_MISSING` 0 (dev helper'sız akışta; 17 #1 çözülmediyse belgelenmiş istisna).
- 10 açık senaryo `/dev/evaluate`'te pass.
- Hata enjeksiyonu matrisi geçti.
- Lead başına en fazla bir sipariş.
- Giden her para tutarı teklif ya da liste fiyatı.
- Garanti sözlüğü ihlali 0.
- Kanal değişince bilinen bilgi yeniden sorulmadı.
- Pano ve karar izi çalışıyor.

---

## 19. İş paketleri (sırayla; her biri "bitti" tanımıyla)

- [ ] **M0 — Kurulum:** Depo iskeleti (§3), `.env` (anahtarı takım verir), `GET /me` ve `/runs/current` çalışıyor, seed'ler yüklendi. *Bitti:* `python -m agent.runtime.main --check` run türünü ve saati yazdırıyor.
- [ ] **M1 — Üç kanal uçtan uca (tavan 50 riski):** lead_014 dev run'da: sesli oturum (start, 2–3 tur, end) → `POST /quotes` (EARLY20) → WhatsApp mesajı → e-posta mesajı → (dev helper ile) onay → hold → confirm → PATCH + activity. *Bitti:* Üç kanalın her biri sandbox'ta başarılı; sc_02 ve sc_13 `/dev/evaluate`'te değerlendirildi.
- [ ] **M2 — Güvenlik omurgası:** compliance (I1–I13), idempotency ve outbox, olay döngüsü ve tekilleştirme, lead aktörü, limiter, yerel DNC. *Bitti:* sc_05 ve sc_07 pass; hata enjeksiyonunda tek sipariş; audit 0.
- [ ] **M3 — Satış beyni:** NLU şeması ve önbellek, keşif (R37), öneri, liste fiyatı, itiraz kütüphanesi (03), teklif kapısı, kampanya seçimi, uygunluk, iki anahtarlı evet, şablonlar TR/EN. *Bitti:* sc_01, 02, 03, 08, 14 pass.
- [ ] **M4 — Takip ve sağlamlık:** kanal seçimi ve kadans (run saati), thread ve `in_reply_to`, opt-out, döngü tespiti, insan devri, sızıntı filtresi, yetki ve injection işaretleri. *Bitti:* sc_04, 06, 13 pass; hata enjeksiyonu matrisi geçti.
- [ ] **M5 — Eval döngüsü:** dev lab koşucusu, rapor (05 §6), kendi simülatörümüz, en az bir önce/sonra deneyi (track D kanıtı). *Bitti:* `eval/rounds/` altında en az iki tur ve değişiklik günlüğünde bir kayıt.
- [ ] **M6 — Demo ve teslim:** pano, demo senaryosu, `docs/teslim/teknik-aciklama.md` (şablondan), bilinen sınırlamalar. *Bitti:* 3–4 dk demo iki kez prova edildi; Agent Testing Lab'de ölçümlü açık test çalışması var.

---

## 20. Teslimler ve demo

**Teslimler** (challenge sayfası):
1. Çalışan ürün ve canlı demo.
2. Kaynak kod.
3. Tek sayfalık teknik açıklama ve bilinen sınırlamalar (`docs/teslim/teknik-aciklama-sablonu.md`).
4. Seçilen track için ölçülebilir kanıt. Önerilen: **C (Reliable Booking)** ve **D (Eval-Driven)**.
5. İncelenebilir lead durumu, olaylar ve siparişler.
6. Agent Testing Lab'de ölçümlü en az bir açık test çalışması.

**Demo akışı** (3–4 dk, gerçek API çağrılarıyla):
1. lead_014 ile sesli oturum: keşif, seyahat itirazı ("uçak ve otel dahil değil"), yatırımcı garantisi sorusu ("başvuru, garanti değil").
2. Teklif ($231,20, EARLY20) ve açık evet; onay → hold → confirm.
3. WhatsApp takibi; bilinen bilgi yeniden sorulmuyor.
4. lead_009'a temas yok, audit 0.
5. Confirm yanıtı kaybı enjeksiyonu → tek sipariş.
6. Panoda karar izi ve `/dev/evaluate` sonuçları.

---

## 21. Yapılmayacaklar

- LLM'in fiyat, taviz ya da sipariş kararı vermesi.
- Persona'ya prompt injection, sahte aciliyet, sahte sosyal kanıt.
- Yaş ya da profil çıkarımı.
- İletişim saati kısıtı (kapsam dışı).
- `/personas` çağrısı; hidden run'da `/dev/*` ya da reset.
- API anahtarı oluşturmak (takım yapar).
- Gerçek e-posta, telefon ya da web zenginleştirme.
- RL ya da öğrenen strateji.
