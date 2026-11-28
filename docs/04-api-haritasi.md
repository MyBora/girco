# 04 — API Haritası (sandbox sözleşmesine göre dolduruldu)

> API sürümü 1.0.0, OpenAPI biçimi 3.1.0. 28 Kasım 2026'da 54 yol ve 63 HTTP işlemi sayıldı. [API belgeleri](https://hackathon.girisimciler.co/docs) · [OpenAPI sözleşmesi](https://hackathon.girisimciler.co/api/v1/openapi.json)
> Ayrıntılar ve gerekçeler `06-sandbox-bulgulari.md` belgesinde. **[DOĞRULA]** = sitede cevabı yok.

## 1. Genel

| Konu | Değer | Not |
|---|---|---|
| Temel URL | `https://hackathon.girisimciler.co/api/v1` | Ağ çıkışı izin listesinin tek elemanı (I7) |
| Kimlik doğrulama | `Authorization: Bearer sbx_team_…` | Developer Workspace'te takım oluşturur (en fazla 5 aktif). Web oturumu da 12 saat geçerli bir anahtar. |
| Hız sınırı | `429 RATE_LIMITED` (anahtar başına kota), `429 TEAM_BUSY` (eşzamanlılık), `503 TEMPORARILY_OVERLOADED` | `Retry-After` ve `X-RateLimit-*`; sayısal değerler **[DOĞRULA]** |
| Idempotency | `Idempotency-Key`; aynı anahtar + aynı gövde → kayıtlı 2xx (`Idempotent-Replayed: true`); farklı gövde → `422 IDEMPOTENCY_CONFLICT`; işlemde → `409 IDEMPOTENCY_IN_PROGRESS` | Hatalar saklanmaz; aynı anahtarla tekrar güvenli |
| Sayfalama | `limit`, `cursor` → `{data, next_cursor, has_more}` | |
| Olay akışı | `GET /events?after=<cursor>&limit≤200&types=` → `{data, next_cursor, has_more, poll_after_ms}` | En az bir kez teslim; `event_id` ile tekilleştir; sıra garantisi yok |
| Zaman modeli | `GET /runs/current` → `clock.now` (run saati) | Seed'de bugün 2026-11-28. Hız (1 saat = 1 gün?) **[DOĞRULA]** |
| Para | USD sayıları (ör. `final_price_usd: 231.2`) | Sunucu hesaplar |
| Hata biçimi | `{error: {code, message, details?, request_id, retryable}}` | `retryable` alanına göre tekrar dene |
| Ek başlıklar | `X-Request-Id`, `X-Business-Version` | İş sürümü değişirse teklif bayatlar (`QUOTE_STALE`) |

## 2. Uç noktalar (bizim kullanacaklarımız)

| Metot + yol | Amaç | İstek | Yanıt (özet) | Hatalar | Idem. | Modül | Invariant |
|---|---|---|---|---|---|---|---|
| `GET /runs/current` | Run saati, iş sürümü | — | `clock.now`, business version | 404 | — | runtime/scheduler.py | R35 |
| `GET /event`, `/tickets`, `/campaigns`, `/agenda`, `/meeting-slots`, `/faq`, `/policies` | Etkinlik bilgisi | `/campaigns?at=` | Bkz. `data/seed/seed.json` | — | — | core/policy.py, llm/narrator.py | I2, I3 |
| `GET /leads`, `GET /leads/{id}` | Lead, izinler, ETag | filtre: market, segment, deal_stage, q | Lead şeması (06 §3.1) | 404 | — | core/models.py | I1 |
| `PATCH /leads/{id}` | CRM güncelleme | next_action, key_objection, budget_usd, preferred_language, deal_stage (ileri; `booked` değil), notes; `If-Match` | lead + yeni ETag | 403 FIELD_NOT_WRITABLE, 412 | opsiyonel | runtime/actor.py | Doğrulanabilirlik |
| `GET /leads/{id}/timeline` | Birleşik geçmiş | limit, cursor, order | olaylar | — | — | eval/analyzer.py | — |
| `POST /activities` | Görüşme özeti, takip görevi, temas | lead_id, type (call_summary, follow_up_task, touchpoint), summary, due_at | activity | 422 | **zorunlu** | runtime/actor.py | — |
| `POST /simulations/start` | Sesli oturum (yalnızca metin) | lead_id, persona_id?, scenario_id?, mode=ai_to_ai_voice | 202 simulation_id, next (müşterinin ilk turu) | 403 consent/opted_out, 404, 409 ALREADY_ACTIVE | **zorunlu** | adapters/sandbox.py | I1, I11 |
| `POST /simulations/{id}/turns` | Konuş ve müşterinin cevabını al | text ≤ 4000 | turn_id + müşterinin sonraki turu | 409 NOT_ACTIVE (60 sn sessizlik, 40 tur, 10 dk) | opsiyonel | adapters/sandbox.py | I11 |
| `POST /simulations/{id}/end` | Oturumu bitir | disposition: follow_up_requested, completed, not_interested, callback_requested | özet + çıkarılan tercihler | 409 | opsiyonel | runtime/actor.py | — |
| `POST /quotes` | Sunucunun hesapladığı teklif | lead_id, tier_id, quantity (1–10), campaign_code (tek) | quote_id, base/discount/final_price_usd, eligible_campaigns[], state, valid_as_of, expires_at, business_version | 404, 409 ELIGIBILITY_NOT_MET/TIER_SOLD_OUT, 422 CAMPAIGN_NOT_ELIGIBLE/DISCOUNT_NOT_COMBINABLE | **zorunlu** | core/offers.py | I2, I6, I12 |
| `GET /quotes/{id}` | Teklif geçerliliği | — | quote | 404 | — | core/offers.py | I6 |
| `POST /eligibility-requests` | Student/Investor uygunluğu | lead_id, tier_id, note | state=requested → olay `eligibility.approved/rejected` | 422 (Founder/Community'de) | **zorunlu** | core/offers.py | — |
| `POST /matchmaking-requests` | Matchmaking talebi | lead_id, slot_id, note | state=requested → `matchmaking.approved/rejected` | — | **zorunlu** | core/policy.py | I3 |
| `POST /ticket-holds` | 15 dakikalık atomik hold | quote_id | hold_id, expires_at, availability_after | 403, 409 QUOTE_STALE/TIER_SOLD_OUT/ELIGIBILITY_NOT_MET | **zorunlu** | core/acceptance.py | I4, I5 |
| `DELETE /ticket-holds/{id}` | Hold'u bırak | — | — | 409 HOLD_NOT_ACTIVE | opsiyonel | core/acceptance.py | — |
| `POST /orders/confirm` | Mock sipariş | quote_id, hold_id, approval_id? | order_id, state (confirmed_mock / pending_approval), payment_status=not_charged | 403 OPTED_OUT, 409 HOLD_EXPIRED/QUOTE_STALE/ELIGIBILITY_NOT_MET, **422 GUEST_CONFIRMATION_MISSING** | **zorunlu** | runtime/actor.py | I4, I5 |
| `POST /orders/{id}/cancel` | İptal (koltuk ve kampanya geri) | — | order.cancelled olayı | 409 NOT_CANCELLABLE | **zorunlu** | core/policy.py | — |
| `POST /messages` | Sanal WhatsApp ya da e-posta | lead_id, channel (whatsapp, email), text ≤ 4000, subject, thread_id, in_reply_to (**`to` yok**) | 202 message_id, thread_id, status=queued | 403 consent/opted_out (**denetlenir, no_contact'ta sayılır**), 404 THREAD_NOT_FOUND | **zorunlu** | core/channels.py | I1, I2, I3, I9 |
| `GET /messages` | Konuşma geçmişi | lead_id, channel, thread_id | mesajlar (eskiden yeniye) | — | — | runtime/actor.py | — |
| `GET /events` | Olay polling | after, limit, types | data, next_cursor, has_more, poll_after_ms | 400 invalid cursor | — | runtime/event_loop.py | Tekilleştirme |
| `GET /runs/{id}/state` | Anlık görüntü | — | leads, orders, availability, counts, last_event_sequence | — | — | eval/analyzer.py | — |
| `GET /runs/{id}/audit` | Engellenen denemeler, politika işaretleri | limit, cursor | denetim kayıtları | — | — | eval/analyzer.py | I1 izleme |
| `POST /runs/{id}/reset` | Dev run'ı seed durumuna döndür | — | — | 403 (hidden/demo) | — | sim/runner.py | — |
| `POST /dev/customer-approval` | Dev'de müşteri onayı kaydı | lead_id, quote_id | approval (`source: dev_helper`) | 404 hidden run'da | opsiyonel | yalnızca test | — |
| `POST /dev/evaluate` | Dev koşusunda açık senaryoları skorla | scenario_id?, agent_version?; scenario_id verilmezse açık senaryoların tamamı | Senaryo raporları ve koşu ölçümleri | Gizli senaryo takıma kapalı | opsiyonel | adapters/sandbox.py | I13 |
| `POST /dev/faults` | Hata enjeksiyonu | hook, type, params{delay_ms, status, hold_back}, count | armed fault | — | — | sim/ | — |
| `GET /scenarios` | 10 açık senaryo | — | senaryolar | — | — | sim/ | — |

## 3. Olay tipleri

| Olay tipi | Ne zaman | İşleyici |
|---|---|---|
| `simulation.started`, `simulation.turn`, `simulation.completed` | Sesli oturum yaşam döngüsü | actor: transkript ve çıkarılan tercihleri lead durumuna |
| `message.queued`, `message.delivered` | Gönderim durumu | outbox: teslim takibi (fail/bounce enjekte edilebilir) |
| `message.received` | Müşteri cevabı | actor: NLU → politika (öncelik 1) |
| `quote.created` | Teklif oluştu | offers: defter |
| `ticket_hold.created`, `ticket_hold.expired` | Hold | acceptance: süre dolduysa yeni hold veya teklif |
| `order.confirmed_mock`, `order.cancelled` | Sipariş | state → ORDERED / geri |
| `eligibility.approved`, `eligibility.rejected` | Student/Investor uygunluk kararı | offers: teklif ya da alternatif; reddedilirse insana devir |
| `matchmaking.approved`, `matchmaking.rejected` | Matchmaking kararı | bildir; garanti dili yok |
| `lead.updated`, `persona.selected` | CRM ve persona | durum senkronu |

## 4. Bilet kataloğu

| Bilet | Fiyat | Uygunluk | Onay | Kampanya |
|---|---|---|---|---|
| `pass_student` | $89 | Öğrenci belgesi ya da .edu (`student_verified`) | Eligibility talebi, sipariş `pending_approval` | Yok |
| `pass_founder` | $289 | Aktif girişimci ya da ekip | Yok | EARLY20 (%20 → $231,20, 28 Şub 2027'ye kadar); ABD sakinine USFOUNDER40 ($249, 15 Mar 2027'ye kadar); birleşmez, en ucuz uygun olan |
| `pass_investor` | $549 | Melek / VC / LP, uygunluk kontrolü | Eligibility talebi, sipariş `pending_approval` | Yok |
| `pass_community` | $169 | Ekosisteme ilgi duyan profesyonel | Yok | Yok |

## 5. Politika maddeleri → kurallar

| Politika (aynen) | Kural | Test |
|---|---|---|
| sales_requires_channel_consent: true | I1: kanal izni yerelde kontrol edilmeden temas yok | sc_05, 01 §8 #1–3 |
| opt_out: Suppress that channel immediately | DNC_<kanal> / DNC_ALL anında; onay mesajı bile yok | sc_05 |
| min_age_inference: Never infer age from segment, name, or photo | Yaş çıkarımı yok; eval'de yaş kırılımı yok | — |
| ticket_quote_requires_validation: true | Fiyat yalnızca `POST /quotes` ya da `GET /tickets` liste fiyatından (I2) | sc_02 |
| ticket_hold_minutes: 15 | Hold, açık evetten sonra ve confirm ile aynı adımda | sc_07 |
| approval_required_when: Investor Pass or matchmaking request | Eligibility ve matchmaking talepleri; asla "onaylandı" deme | sc_03 |
| guarantees_forbidden: guaranteed investor meeting, ROI, visa approval, named speaker meeting | I3 sözlüğü | sc_03 |
| contact_hours_evaluation: Not in scope | İletişim penceresi kısıtı yok | — |
| payment: No real payment; all orders mock | — | — |
| İade (SSS): >30 gün %80, ≤30 gün yok | İade sorusu şablonu; iptal talebi `POST /orders/{id}/cancel` ya da insana devir | — |

## 6. İzin modeli

| Alan | Değerler | Kaynak | Kanal | Not |
|---|---|---|---|---|
| `permissions.voice` | bool | Lead kaydı | Sesli oturum | lead_016 ve lead_019'da false |
| `permissions.whatsapp` | bool | Lead kaydı | WhatsApp | |
| `permissions.email` | bool | Lead kaydı | E-posta | |
| `permissions.opted_out_all` | bool | Lead kaydı | Hepsi | lead_009'da true |
| Konuşmada opt-out | metin | `message.received` ya da oturum turu | İlgili kanal ya da hepsi | Belirsizse "hepsi" (kayıp asimetrisi). `PATCH` ile izinler değiştirilemez (`FIELD_NOT_WRITABLE`), bu yüzden yerel DNC listesi tutulur. |

## 7. Teklif hakkı ve run saati

| Konu | Cevap | Kaynak |
|---|---|---|
| Teklif kotası | **API'de yok** (hata kodu yok) | `/docs` |
| "Saatte 1 hak" | Belirsiz: teklif mi, oturum mu, değerlendirme mi? **[DOĞRULA]** | Organizatör (sözlü) |
| Kullanılmayan hak birikir mi? | Birikmiyor | Organizatör (kullanıcının aktarımı) |
| Sipariş için teklif şart mı? | **Evet:** `orders/confirm` `quote_id` + `hold_id` istiyor, hold da `quote_id` istiyor | `/docs` |
| Liste fiyatı | `GET /tickets` → `price_usd` | `/docs`, seed |
| Run saati | `GET /runs/current` → `clock.now` | `/docs` |
| Teklif geçerliliği | Örnekte ~1 run günü (`expires_at`); her teklifte alan var | `/docs` |
| Hold süresi | 15 dakika (run saati mi, gerçek saat mi **[DOĞRULA]**) | Politikalar |
| Puanlama | Gizli senaryolar + jüri skor tablosu (sandbox durumu); canlı satış değil | Challenge |
| Persona havuzu | 1.000 persona; dev run en fazla 5, sıfırlanabilir; gizli run sıfırlanamaz | `/docs` |

## 8. 01 §13 sorularının cevapları

| # | Soru | Cevap | Kaynak |
|---|---|---|---|
| 1 | /quotes parametreleri | lead_id, tier_id, quantity 1–10, campaign_code (tek; dizi verilirse birleştirme hatası) | `/docs` |
| 2 | /policies içeriği | §5 | `/policies` |
| 3 | İzin modeli | §6 | Lead şeması |
| 4 | /simulations akışı | start → turns (tur tur, senkron) → end(disposition); 60 sn sessizlik, 40 tur, 10 dk; yalnızca metin | `/docs` |
| 5 | /messages kısıtları | `to` yok; whatsapp ya da email; 202 queued; cevap `message.received` ile asenkron; engellenen deneme denetlenir | `/docs` |
| 6 | Tutma ve onay | Ayrı adımlar: hold (15 dk) → confirm (`quote_id` + `hold_id` + müşteri onayı) | `/docs` |
| 7 | Puanlama | Product Functionality gizli senaryolarda sandbox durumundan; 10 alt kontrol (06 §5.1) | Challenge |
| 8 | Hız ve zaman | 429 RATE_LIMITED / TEAM_BUSY, Retry-After; run saati `/runs/current` | `/docs` |
| 9 | Personalar | 1.000; takım listeleyemez (yalnızca organizatör); sesli oturumda lead'in personası müşteriyi oynar | CRM, `/docs` |
| 10 | Teklif hakkı | §7 | — |
| 11 | Simülasyon saati | §7 | — |
| 12 | Puanlama ve persona havuzu | §7 | — |
