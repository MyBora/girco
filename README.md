# Global Connect · Diaspora AI Sales Agent

Girişimciler Global Connect hackathonu için outbound satış ajanı. Ajan, organizatörün sandbox'ında dünyadaki Türk girişimcilere kurgusal bir İstanbul startup etkinliğinin (15–16 Mayıs 2027) biletlerini satar. Kanallar: simüle sesli oturum (AI↔AI, metin), sanal WhatsApp ve sanal e-posta. Başarı, sandbox durumunda doğrulanabilir sonuçla ölçülür: doğru bilet ve fiyat, tek sipariş, izinlere uyum, kanallar arası bağlam.

> Ajan yerelde dört bilet türünü işliyor. Student ve Investor Pass için organizatörün uygunluk kararını, ardından müşterinin güncel teklife onayını bekliyor. 28 Kasım’daki `5d8de97` sürümünde 100/100 persona davranış testi geçti ve 21 mock sipariş oluştu. Ana track **C · Reliable Booking & Recovery**. [Site incelemesi ve yerel test raporu](eval/rounds/site-contract/rapor.md)

## Atlas panosunu açın

Ekip panosu ve satış ajanı `feat/dashboard` dalında birlikte çalışır. Jüride gösterilen kayıtlı satışı kendi bilgisayarınızda açmak için depo kökünde:

```sh
git fetch origin
git switch feat/dashboard
git pull --ff-only
uv run --frozen python -m dashboard.server --replay dashboard/replays/founder-sale.json --port 8129
```

[Satışı göster · olay 20](http://127.0.0.1:8129/?lead=lead_014#/replay?seq=20) bağlantısını açıp **Inspect order references** bölümünü genişletin. Kayıt resmî dev koşusundan alınmıştır. Bu komut takım anahtarı gerektirmez. Yeni bir yerel satış çalıştırmak veya güncel resmî koşuya bağlanmak için [pano kurulumuna](dashboard/README.md) bakın.

## Belgeler

Satış, kanal geçişi, sipariş ve ölçüm için hangi kararların kodda çalıştığını [A–D strateji kararlarından](docs/strateji-kararlari.md) inceleyebilirsiniz. [A–D kararlarının yerel karşılaştırması](eval/rounds/strategy-integration-local/rapor.md) · [Son yerel deney ve 682 testin sonucu](eval/rounds/event-information-local/rapor.md)

Projeyi devralan ekip üyesi [güncel ChatGPT devrinden](docs/devir/GUNCEL_DEVIR.md) başlayabilir. Son resmî 9/10, `lead_010` için açık kalan kontrol, 27 yeni müşteri yolculuğu ve kararların gerekçeleri bu belgede. [Yeni ajana gönderilecek prompt](docs/devir/sonraki-ajana-prompt.txt)

| Belge | İçerik |
|---|---|
| [docs/07-uygulama-spesifikasyonu.md](docs/07-uygulama-spesifikasyonu.md) | **Başlangıç noktası.** Kesinleşmiş kararlar, modüller, akışlar, invariantlar, bilinmeyenler, iş paketleri |
| [docs/06-sandbox-bulgulari.md](docs/06-sandbox-bulgulari.md) | Sandbox'ın gerçek kuralları, API sözleşmesi, puanlama, açık senaryolar |
| [docs/04-api-haritasi.md](docs/04-api-haritasi.md) | Uç nokta → modül → invariant eşlemesi |
| [docs/03-satis-oyun-kitabi.md](docs/03-satis-oyun-kitabi.md) | Hedef kitle, segmentler, TR/EN konuşma ve takip şablonları, itiraz kütüphanesi |
| [docs/05-calisma-dongusu-ve-eval.md](docs/05-calisma-dongusu-ve-eval.md) | Eşzamanlılık, öncelik kuyruğu, eval modeli, otomatik iyileştirme döngüsü |
| [docs/02-yol-haritasi.md](docs/02-yol-haritasi.md) | Yol haritası, risk kaydı, kesme listesi |
| [docs/01-arastirma-ve-tasarim.md](docs/01-arastirma-ve-tasarim.md) | Araştırma: pazarlık, oyun teorisi, YZ'ye karşı YZ; mimari gerekçeleri; 54 test senaryosu |
| [docs/README.md](docs/README.md) | Belge dizini |

## Veri

- `data/seed/`: Sandbox sayfalarındaki seed verisinin kopyası (etkinlik, biletler, kampanyalar, program, politikalar, SSS, 24 lead). Tamamen sentetik.
- `data/site/docs.txt`: Sandbox API dokümanının metin hâli.

## Ekip için çalıştırma

Ajan ve jüri panosunu aynı kayıt dosyasında başlatmak için `uv run --frozen python -m dashboard.launch` komutunu kullanın. [Yerel ve resmî dev ortamı için pano kurulumu](dashboard/README.md)


```powershell
git switch feat/dashboard
uv sync --locked --python 3.12
uv run pytest -q
uv run python -m agent.runtime.main --check
uv run python -m agent.runtime.main --m1
uv run python -m agent.runtime.main --m2
```

Varsayılan çalıştırma tamamen yereldir. `--m1` tek müşteriyi, `--m2` zamanı gelen ve desteklenen bilet yolculuklarına uygun müşterileri bir tur işler. Tek müşteri sınırı için `--m2 --lead lead_014`, sürekli çalıştırmak için `--m2 --watch` kullanın. Süreç ilk turu ve sonrasında iş yaptıkça tur özetini yazar. Ctrl+C ile durdurup aynı SQLite dosyasıyla devam edebilirsiniz. Bağımsız deneme için `--db .runtime/deneme2.sqlite` gibi kullanılmamış bir yol verin.

### Dil modeli ve dev run

Yerel `.env` dosyası yoksa ekip `.env.example` dosyasından bir kopya oluşturur. `LLM_API_KEY` OpenAI anahtarıdır. Önerilen başlangıç modeli `gpt-6-luna`. Model düşük reasoning effort ile müşterinin yanıtını sınıflandırır. Çıktı şemaya uymadığında onay durur. Yerel sandbox ile ücretli algılamayı ayrı denemek için `uv run python -m agent.runtime.main --m1 --with-llm` kullanılır. Bu seçenek yalnızca model çağrılarında ağ kullanır. Anahtarın ve ham model isteklerinin ekip deposunun dışında tutulması gerekir.

Takım yarışma penceresi açılınca Developer Workspace'ten agent anahtarını alıp `SANDBOX_API_KEY` alanına girer. Organizatör izin verdiğinde ve takım çalıştırmayı onayladığında:

```powershell
uv run python -m agent.runtime.main --check --live-dev
uv run python -m agent.runtime.main --m1 --live-dev --evaluate
uv run python -m agent.runtime.main --m2 --lead lead_009 --live-dev --evaluate
```

Ekip gizli koşu için izin verdiğinde `--live-hidden` seçeneği kullanılabilir. Ajan sunucunun bildirdiği koşu türünü ve kimliğini denetler. Gizli koşunun ayrı durum dosyası `.runtime/hidden.sqlite` olur. Bu kipte ücretli dil algılaması ayrıca `--with-llm` gerektirir. Geçerli müşteri yanıtına ve güncel teklife bağlı sunucu onayı beklendiği sürece rezervasyon açılmaz.

Dev testinde kayıt yardımcısı isteniyorsa yerel `.env` içinde `DEV_APPROVAL_HELPER=true` gerekir. Yardımcı ancak güncel teklife bağlı açık müşteri cevabından sonra çalışır. Skorlar `eval/rounds/<UTC>/scores.json` içine yazılır. Aynı takım run'ında tek uygulayıcı kullanın. Yerel kilit aynı SQLite dosyasını paylaşan iki süreci engeller. Başka bir makineden aynı müşteriye bağımsız bir ajan başlatılması ayrı koordinasyon gerektirir. Organizatör aynı run kimliğini sıfırlamışsa yerel durumu yeni bir `--db` dosyasında başlatın.

Yetkili dev koşusunda `--evaluate` tek başına M1 için sc_02 ve sc_13, M2 için sc_05 ve sc_07 skorunu ister. Bir açık senaryo seçmek için örneğin `--evaluate sc_08`, on açık senaryoyu birlikte ölçmek için `--evaluate all` kullanılır. Yukarıdaki M2 komutu kuyruğu opt-out yapan lead_009 ile sınırlar. Doğal satın alma onayı dev ortamında `customer.approval_recorded` olayıyla doğrulandı. Tamamlanan açık test satışını mevcut yerel kontrol noktasıyla yeniden okumak için `uv run --frozen python -m eval.verify_sale --open-scenario sc_13 --lead lead_014` çalıştırılır. [Resmî skor ve sipariş makbuzu](eval/rounds/20261129T063622234573Z/rapor.md)

## İsteğe bağlı 100 persona değerlendirmesi

```powershell
uv run python -m eval.persona_suite --split all --compare eval/rounds/site-contract/sonuclar.json
```

Günlük geliştirmede `uv run pytest -q` izin, fiyat, sipariş ve diğer regresyon testlerini çalıştırır. Yukarıdaki ayrı komut, 100 sentetik müşterinin sonuçlarını kayıtlı ölçümle karşılaştırır. Aynı vakaları pytest üzerinden seçmek için `uv run pytest -q -m persona` kullanılabilir. [Son tam ölçüm](eval/rounds/site-contract/rapor.md)

İlk temastan siparişe kadar yalnızca yazılı kanala izin veren müşterileri yerelde sınamak için aşağıdaki komutu kullanın. Fiyat verilmesi gereken 112 vaka ve sipariş beklenen 32 vaka ayrıca sayılır. [Lab dışı test sonuçları](eval/rounds/outside-lab-local/rapor.md)

```powershell
uv run --frozen python -m eval.written_journeys --output written-results.json
```

## Ekibin CRM görünümü

Yerel mock çalıştırmasından sonra aşağıdaki komutlar mevcut SQLite dosyasından müşteri iş listesini oluşturur ve tarayıcıda açar.

```powershell
uv run python -m agent.runtime.crm_view
Start-Process .runtime/crm.html
```

Sunum için aynı kaydı büyük metin ve görüşme örneğiyle açmak üzere `uv run python -m agent.runtime.crm_view --presentation --output .runtime/crm-sunum.html` komutunu kullanın. Mevcut bir kayıt dosyasını `--db` ile seçebilirsiniz. Panelde **Sunum görünümü** düğmesi iki görünüm arasında geçiş yapar. Bir sayaca tıklamak ilgili müşteri listesini, **Müşteri kaydını aç** bağlantısı ise örneğin kaynak kaydını açar.

Önce devralınacak işler ve yanıt bekleyen müşteriler görünür. Bir kartı açınca görüşme özeti, müşterinin mesajı, kanal izinleri, teklif ve doğrulanan sipariş görülebilir. Sayaç yalnızca bu çalıştırmada ajanın doğruladığı siparişleri içerir. Kartlar sayfanın oluşturulduğu andaki durumu gösterir. Yenilemek için komutu tekrar çalıştırın. Başka bir kayıt dosyası için `--db`, dosyada birden çok çalıştırma varsa `--run`, çıktı konumu için `--output` kullanılabilir. [Tasarım ve doğrulama](docs/crm-tasarimi.md)

**Seyahat itirazı deneyi.** Müşteri otelin fiyata dahil olup olmadığını sorar ve standart yanıtın ardından seyahat konusunu tekrar açarsa ajan bir sonraki benzer görüşmeden itibaren iki onaylı metni karşılaştırır. CRM kartında soru, dayanak, gönderilen metin ve hemen sonraki müşteri sözü görünür. Üst panelde iki yanıtın açık teklif talepleri, tekrarlar, retler ve iletişimden çıkışları ayrı sayılır. Karar için aynı çalıştırma, bilet, dil ve sesli turda sekiz çiftin gözlemi gerekir. Bu sayı bir test çalıştırma talimatı değildir. Deney yeni yerel mock görüşmelerinde açıktır. Yetkili dev çalıştırmasında yeni görüşmeler için ayrıca `--travel-pilot` seçilir. Hidden çalıştırmasında deney kapalıdır. [Karar kuralı ve yerel örnek](eval/rounds/travel-pilot-local/rapor.md)
