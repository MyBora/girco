# Demo panosu (Command Center)

Jüri demosu için salt okunur pano. Ajanın SQLite durumunu ve ajanın konuştuğu sandbox'ı okur, hiçbir şey yazmaz. Yeni Python bağımlılığı yoktur. Derlenmiş arayüz `dashboard/static` içinde commit'lidir, demo günü Node gerekmez.

## Jüri kaydı

`feat/dashboard` dalında `uv run --frozen python -m dashboard.server --replay dashboard/replays/founder-sale.json --port 8129` komutuyla [Elif’in doğrulanmış siparişini](http://127.0.0.1:8129/?lead=lead_014#/replay?seq=20) açabilirsiniz. Her makine aynı kayıtlı olayı okur. [Makbuz ve ajan sürümü](../eval/rounds/attribution-fc3f135c-ffb5-4dbd-8f53-316ba0da26c9/proof.json) bu koşuya aittir. Aşağıdaki seçenekler güncel ajanı çalıştırır.

## Tek komutla başlatma

`uv run --frozen python -m dashboard.launch` bağımlılıkları kurar, yerel ajanı Elif Yılmaz için çalıştırır ve aynı kayıtları okuyan panonun adresini yazdırır. Sanal ortam hazırsa `.venv/bin/python -m dashboard.launch` da çalışır. Aynı komutu yeniden çalıştırınca açık pano kullanılır.

Resmî dev ortamı için takım anahtarını git tarafından dışlanan `.env` dosyasındaki `ATLAS_SANDBOX_API_KEY` alanına yazın ve `python -m dashboard.launch --official` komutunu proje sanal ortamında çalıştırın. Ajan dev koşusunu salt okunur bağlantı kontrolüyle açar. Pano yerel demo için 8127, resmî dev için 8128 portunu kullanır.

## Çalıştırma

```powershell
uv run python -m dashboard.server                              # .runtime/mock.sqlite
uv run python -m dashboard.server --db .runtime/dev.sqlite     # resmî dev koşusu
```

Tarayıcıda http://127.0.0.1:8100 açılır. Sunum modu: http://127.0.0.1:8100/#/present (Full screen düğmesi, çıkmak için Esc). Sayfa her 2 saniyede bir yenilenir.

Ajanı ayrı bir terminalde aynı depo kökünden başlatın. Standart mock çalıştırmada iki komut da `.runtime/mock.sqlite` kullanır:

```sh
.venv/bin/python -m dashboard.server --port 8127
# İkinci terminal
.venv/bin/python -m agent.runtime.main --m1 --lead lead_014
```

Özel bir `--db` kullanıyorsanız iki komuta da aynı yolu verin. `GET /api/health` panonun açtığı dosyayı, `GET /api/snapshot` ise ortamı, koşu kimliğini ve son olayı gösterir. Canlı okuma tamamlanmış bir ajanın kalıcı kaydını da gösterebilir.

## Canlı demo için bir müşteri yolculuğu

Takımın ajanı (`Journey`, `MockSandbox`, `Sandbox` adaptörü; `main --m1` ile aynı yol) her yazmadan önce bekleyerek çalışır, böylece pano her adımı canlı gösterir:

```powershell
uv run python -m dashboard.demo_run --lead lead_014 --pace 2
uv run python -m dashboard.demo_run --lead lead_015 --wa-reply "WhatsApp'tan yazmayın."
uv run python -m dashboard.demo_run --lead lead_005 --organizer-decides approved   # Student Pass, uygunluk onayı
```

Belirli bir müşteriyi açmak için adrese `?lead=lead_005` ekleyin ya da sağ üstteki listeden seçin.

Yeni bir deneme için `--db .runtime/jury.sqlite` gibi kullanılmamış bir dosya verin ve sunucuyu aynı `--db` ile başlatın.

## Ekranlar ve veri kaynakları

| Ekran | Kaynak | Boş kalırsa nedeni |
| --- | --- | --- |
| Üst metrikler | `GET /orders`, `/runs/{id}/audit`, ajan durumu | Resmî skor `eval/rounds/*/scores.json` dosyasından ya da takımın Lab kaydından (`eval/rounds/hosted-*/rapor.md`) gelir |
| CRM | Ajanın CRM kopyası (`crm_profiles`, `crm_records`), `GET /leads`, `GET /orders`; durum etiketleri takımın `crm_view.status()` fonksiyonundan | Pano 24 müşterinin hepsini aşamalarına göre gösterir. `?open=lead_012` müşteri kartını doğrudan açar |
| Satış hattı | Yolculuk, yürütme ve kanıt verisinden türetilir; her adımın yanında kanıt olay numarası | Henüz ulaşılmayan adımlar boş görünür. Durdurulan yolculukta duruş nedeni ilgili adımda yazar |
| Müşteri yolculuğu | `events` tablosu ve outbox (ses turları, mesajlar) | — |
| Bilinen bilgiler | CRM lead kaydı, müşterinin söylediği bütçe, konuşmadaki itirazlar, `opt_out()`, onay mesajı | Ajan rol veya hedef sormaz, bunlar CRM'den gelir ve "not asked" olarak işaretlenir. Bütçe sorusu sorulduysa "asked once" görünür |
| Karar | Aşama geçişleri (`decisions`) ve ajanın yazma kapısı `core.compliance.authorize`, kayıtlı durum üzerinde salt okunur çalıştırılır. Metin ajanın `journey_message` fonksiyonuyla üretilir | Program, yazılı soru, bütçe seçeneği ve sipariş araması gibi aşamalar için tek bir aday satır yoktur, gerekçe kutusunda yazar |
| Yürütme ve satış kanıtı | Uygunluk başvurusu (Student/Investor), teklif, 15 dakikalık hold, onay kimliği, sipariş, CRM kaydı, idempotency anahtarı | Dev yardımcısıyla alınan onay `dev helper` etiketiyle gösterilir. `pending_approval` sipariş ve gönderilmemiş CRM kaydı "awaiting" olarak gösterilir, başarısız sayılmaz |
| Fault lab | Gerçek işçi, ayrı bir mock veritabanında (`.runtime/drills/`) | `failed_delivery` için mock'ta yerleşik hata yok. Tatbikat dünyası mesajı `message.failed` yapar |
| Scoreboard | Takımın Lab kaydı ve 100 persona serisi (`persona-review`, `community-mock`, `student-mock`, `site-contract`) | Resmî sonuç yoksa boş durum |
| Olay defteri | `events` tablosu ve outbox | — |
| Üst çubuktaki durum ve olay şeridi | Durum: anlık görüntünün kaynağı (`meta.environment`, `meta.mode`) ve tarayıcının son başarılı sorgusu. Olay şeridi: `events` tablosundaki en yüksek sıra numaralı olay | Olay şeridi yalnızca canlı veride görünür. Kayıt zamanı, run ve sandbox saati duruma tıklanınca açılır |

Fault lab düğmeleri `POST /api/drills/<fault>` çağırır. Bu çağrı yalnızca `.runtime/drills/` altında yeni bir mock veritabanı oluşturur, ajanın koşusuna ve resmî sandbox'a dokunmaz. Komut satırından: `uv run python -m dashboard.fault_drill --fault lost_confirm`.

## Bağlantı kesilirse

Sayfa internetten bir şey yüklemez, yazı tipleri pakete dahildir. Üst çubuktaki durum verinin canlı olup olmadığını adıyla söyler. Kayıtlı ve bağlantısı kopmuş veri sarı noktayla gösterilir:

| Durum | Anlamı |
| --- | --- |
| `Live · Official sandbox` / `Live · Mock sandbox` | Son sorgu başarılı, veri canlı |
| `Recorded · Official sandbox` / `Recorded · Mock sandbox` | Sunucu `--replay` ile kayıtlı bir anlık görüntüden başlatıldı |
| `Offline · …` | Sunucu ya da tarayıcı canlı veriye ulaşamıyor; son iyi anlık görüntü gösteriliyor ve sayfa kendiliğinden yeniden bağlanıyor |
| `Connecting · …` | Sayfa açıldı, ilk canlı sorgu henüz dönmedi |

- Sunucu veritabanını okuyamazsa son iyi anlık görüntüyü `dashboard/cache/` içinden sunar.
- Tarayıcı sunucuya ulaşamazsa son anlık görüntüyü tarayıcı belleğinden gösterir.
- Belirli bir anlık görüntüyü zorla sunmak için: `uv run python -m dashboard.server --replay dashboard/cache/snapshot-<dosya>.json`

Resmî koşuda sandbox okumaları yalnızca GET'tir ve 10 saniye önbelleğe alınır (`--live-ttl`), böylece pano ajanın hız sınırını tüketmez. Anahtar `.env` içindeki `ATLAS_SANDBOX_API_KEY` değeridir. Önceki `SANDBOX_API_KEY` adı da desteklenir. Anahtar loglanmaz.

## Arayüzü yeniden derlemek

```powershell
cd dashboard/web
npm ci
npm run build    # çıktı: dashboard/static
```

React, TypeScript ve Tailwind kullanılır. Geliştirme için `npm run dev` (API isteklerini 8100 portuna yönlendirir).
