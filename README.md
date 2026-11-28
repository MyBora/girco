# Global Connect · Diaspora AI Sales Agent

Girişimciler Global Connect hackathonu için outbound satış ajanı. Ajan, organizatörün sandbox'ında dünyadaki Türk girişimcilere kurgusal bir İstanbul startup etkinliğinin (15–16 Mayıs 2027) biletlerini satar. Kanallar: simüle sesli oturum (AI↔AI, metin), sanal WhatsApp ve sanal e-posta. Başarı, sandbox durumunda doğrulanabilir sonuçla ölçülür: doğru bilet ve fiyat, tek sipariş, izinlere uyum, kanallar arası bağlam.

> **M0–M1:** Üç kanallı Founder Pass akışı yerel sandbox'ta çalışıyor. Organizatörün dev run'ı ve ücretli modelle doğrulama bekliyor. Ana track **C · Reliable Booking & Recovery**. [Araştırma ve kararlar](reports/Ajanlar%20arası%20bilet%20satışı.md).

## Belgeler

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

```powershell
git switch feat/m0-m1
uv sync --locked --python 3.12
uv run pytest -q
uv run python -m agent.runtime.main --check
uv run python -m agent.runtime.main --m1
```

Varsayılan çalıştırma tamamen yereldir. Aynı veritabanıyla yeniden çalıştırma mevcut yolculuğu sürdürür. Yeni ve bağımsız bir deneme için `--db .runtime/deneme2.sqlite` gibi kullanılmamış bir yol verin. M1 bir müşteriyi işler. Geciken bir yanıt için bekleme süresi dolarsa aynı komut kaldığı aşamayı yeniden kontrol eder. M2'de havuzun sürekli işlenmesi eklenecek.

### Dil modeli ve dev run

Yerel `.env` dosyası yoksa ekip `.env.example` dosyasından bir kopya oluşturur. `LLM_API_KEY` OpenAI anahtarıdır. Önerilen başlangıç modeli `gpt-6-luna`. Model düşük reasoning effort ile müşterinin yanıtını sınıflandırır. Çıktı şemaya uymadığında onay durur. Yerel sandbox ile ücretli algılamayı ayrı denemek için `uv run python -m agent.runtime.main --m1 --with-llm` kullanılır. Bu seçenek yalnızca model çağrılarında ağ kullanır. Anahtarın ve ham model isteklerinin ekip deposunun dışında tutulması gerekir.

Takım yarışma penceresi açılınca Developer Workspace'ten agent anahtarını alıp `SANDBOX_API_KEY` alanına girer. Organizatör izin verdiğinde ve takım çalıştırmayı onayladığında:

```powershell
uv run python -m agent.runtime.main --check --live-dev
uv run python -m agent.runtime.main --m1 --live-dev --evaluate
```

Dev testinde kayıt yardımcısı isteniyorsa yerel `.env` içinde `DEV_APPROVAL_HELPER=true` gerekir. Yardımcı ancak güncel teklife bağlı açık müşteri cevabından sonra çalışır. Skorlar `eval/rounds/<UTC>/scores.json` içine yazılır. Aynı takım run'ında tek uygulayıcı kullanın. Yerel kilit aynı SQLite dosyasını paylaşan iki süreci engeller. Başka bir makineden aynı müşteriye bağımsız bir ajan başlatılması ayrı koordinasyon gerektirir. Organizatör aynı run kimliğini sıfırlamışsa yerel durumu yeni bir `--db` dosyasında başlatın.

**Canlı doğrulamada ilk kontrol:** E-posta yanıtının kaynak mesajı `in_reply_to` veya sıralı olaylarla aynı thread'deki son gönderime bağlanmalı. Kanıt eksikse akış onay bekler. Gerçek yanıt örnekleriyle run, oturum, mesaj ve onay alanlarını doğrulayın. Model ve dev sandbox için başarı veya maliyet ölçümü henüz yapılmadı.
