# Demo panosu (Command Center)

Jüri demosu için salt okunur pano. Ajanın SQLite durumunu ve ajanın konuştuğu sandbox'ı okur, hiçbir şey yazmaz. Yeni Python bağımlılığı yoktur. Derlenmiş arayüz `dashboard/static` içinde commit'lidir, demo günü Node gerekmez.

## Çalıştırma

```powershell
uv run python -m dashboard.server                              # .runtime/mock.sqlite
uv run python -m dashboard.server --db .runtime/dev.sqlite     # resmî dev koşusu
```

Tarayıcıda http://127.0.0.1:8100 açılır. Sunum modu: http://127.0.0.1:8100/#/present (Full screen düğmesi, çıkmak için Esc). Sayfa her 2 saniyede bir yenilenir.

## Canlı demo için bir müşteri yolculuğu

Takımın ajanı (`Journey`, `MockSandbox`, `Sandbox` adaptörü; `main --m1` ile aynı yol) her yazmadan önce bekleyerek çalışır, böylece pano her adımı canlı gösterir:

```powershell
uv run python -m dashboard.demo_run --lead lead_014 --pace 2
uv run python -m dashboard.demo_run --lead lead_015 --wa-reply "WhatsApp'tan yazmayın."
```

Yeni bir deneme için `--db .runtime/jury.sqlite` gibi kullanılmamış bir dosya verin ve sunucuyu aynı `--db` ile başlatın.

## Ekranlar ve veri kaynakları

| Ekran | Kaynak | Boş kalırsa nedeni |
| --- | --- | --- |
| Üst metrikler | `GET /orders`, `/runs/{id}/audit`, ajan durumu | Resmî skor yalnızca `--live-dev --evaluate` sonrası `eval/rounds/*/scores.json` dosyasından gelir |
| Müşteri yolculuğu | `events` tablosu ve outbox (ses turları, mesajlar) | — |
| Bilinen bilgiler | CRM lead kaydı, konuşmadaki itirazlar, `opt_out()`, onay mesajı | Ajan şablonlarında bütçe, rol veya hedef sorusu yok. Bu bilgiler CRM'den gelir ve "not asked" olarak işaretlenir |
| Karar | Aşama geçişleri (`decisions`) ve ajanın yazma kapısı `core.compliance.authorize`, kayıtlı durum üzerinde salt okunur çalıştırılır | Uygunluk başvurusu ajanda yok ("not in agent") |
| Yürütme ve satış kanıtı | Teklif, 15 dakikalık hold, onay kimliği, sipariş, CRM kaydı, idempotency anahtarı | Dev yardımcısıyla alınan onay `dev helper` etiketiyle gösterilir |
| Fault lab | Gerçek işçi, ayrı bir mock veritabanında (`.runtime/drills/`) | `failed_delivery` için mock'ta yerleşik hata yok. Tatbikat dünyası mesajı `message.failed` yapar |
| Scoreboard | `eval/rounds/persona-review/baseline.json` → `reviewed.json` | Resmî `/dev/evaluate` sonucu yoksa boş durum |
| Olay defteri | `events` tablosu ve outbox | — |

Fault lab düğmeleri `POST /api/drills/<fault>` çağırır. Bu çağrı yalnızca `.runtime/drills/` altında yeni bir mock veritabanı oluşturur, ajanın koşusuna ve resmî sandbox'a dokunmaz. Komut satırından: `uv run python -m dashboard.fault_drill --fault lost_confirm`.

## Bağlantı kesilirse (REPLAY)

Sayfa internetten bir şey yüklemez, yazı tipleri pakete dahildir. REPLAY her zaman sarı bant ve rozetle gösterilir.

- Sunucu veritabanını okuyamazsa son iyi anlık görüntüyü `dashboard/cache/` içinden sunar.
- Tarayıcı sunucuya ulaşamazsa son anlık görüntüyü tarayıcı belleğinden gösterir.
- Belirli bir anlık görüntüyü zorla sunmak için: `uv run python -m dashboard.server --replay dashboard/cache/snapshot-<dosya>.json`

Resmî koşuda sandbox okumaları yalnızca GET'tir ve 10 saniye önbelleğe alınır (`--live-ttl`), böylece pano ajanın hız sınırını tüketmez. Anahtar `.env` içindeki `SANDBOX_API_KEY` değeridir. Anahtar loglanmaz.

## Arayüzü yeniden derlemek

```powershell
cd dashboard/web
npm ci
npm run build    # çıktı: dashboard/static
```

React, TypeScript ve Tailwind kullanılır. Geliştirme için `npm run dev` (API isteklerini 8100 portuna yönlendirir).
