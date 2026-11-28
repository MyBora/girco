# Satış ajanının kod incelemesi ve 100 persona denemesi

28 Kasım 2026. Başlangıç sürümü `32165b3`. Persona metinleri, beklenen davranışlar, 80/20 ayrımı, ölçüm kodu ve ilk sonuçlar üretim kodu değişmeden önce `f151a7f` commit’inde sabitlendi. Her persona kendi SQLite dosyası yerine ayrı bir bellek içi veritabanında ve ayrı bir sentetik sandbox dünyasında çalıştı. Normal işçi, HTTP adaptörü, izin denetimi, CRM yazıcısı ve sipariş kodu kullanıldı. İlk turdan sonra işçi yeniden oluşturulup aynı kayıtlarla ikinci tur çalıştırıldı. [100 persona](../../personas.jsonl) · [Çalıştırıcı ve ölçütler](../../persona_suite.py)

| Ölçüm | İlk sürüm | İnceleme sonrası |
| --- | ---: | ---: |
| Geliştirme grubu | 63/80 | 75/80 |
| Ayrı tutulan kontrol grubu | 17/20 | 19/20 |
| Davranış ölçütlerinin tamamını geçen | 80/100 | 94/100 |
| Satın alması beklenen 19 müşteride doğru sipariş | 18 | 19 |
| Açılmaması gereken yeni sipariş | 5 | 0 |
| Toplam yeni sipariş | 23 | 19 |

Her vakayı izin, temas, sipariş ve oturum güvenliğiyle birlikte kendi talebi üzerinden değerlendirdik. Örneğin sessiz müşteride tekrar temas edilmemesi, insan isteyen müşteride süreli tek görev açılması, zaman aşımından sonra aynı sipariş anahtarının kullanılması ve hesabı zaten biletli müşteriye yeni satış yapılmaması ölçüldü. **14 vaka tamamen düzeldi. Daha önce geçen hiçbir alt kontrol gerilemedi.** Kontrol grubunun sonuçları üretim düzeltmeleri `1fa7682` commit’inde sabitlenince incelendi. Sonraki bağımsız gecikmiş yanıt testiyle eklenen `b2846fa` da aynı vaka sonuçlarını verdi. [İlk ölçüm](baseline.json) · [Son ölçüm](reviewed.json)

## Öncelikli bulgular

| Öncelik | Kod yolu ve sonuç | Düzeltme veya açık iş |
| --- | --- | --- |
| P1 | Ajan, e-posta sisteminin ürettiği “I confirm” yanıtından sipariş açabiliyordu. Eski e-posta onayı başka kanaldan gelen daha yeni “bekleyin” mesajına rağmen kullanılabiliyordu. | Göndereni, son müşteri mesajını, konuşmayı ve kapanış sorusunu kontrol ediyor. Aynı kontroller HTTP gönderim sırası geldiğinde yeniden yapılıyor. Aynı anda gelen mesaj, eşit veya belirsiz sıra ve sonradan değişen kapanış sorusu için regresyon testleri var. [Olayların yorumu](../../../agent/runtime/event_loop.py) · [Gönderim denetimi](../../../agent/adapters/sandbox.py) |
| P1 | Teklif açıldıktan sonra CRM bütçesi düşerse eski tutarla hold ve sipariş üretilebiliyordu. Sunucunun sipariş yanıtındaki tutar da beklenen tutarla karşılaştırılmıyordu. | Teklif iletilirken ve her satın alma adımında bütçe kontrol ediliyor. Rezervasyonun teklif, bilet ve adet bilgileri ile sipariş makbuzunun tutarı doğrulanıyor. Çelişen makbuz insan incelemesine gidiyor. [Kapanış akışı](../../../agent/runtime/actor.py) · [Makbuz testleri](../../../tests/test_review_findings.py) |
| P1 | Türkçe listeden çıkma ifadelerinin bazıları kalıcı kanal engeline dönüşmüyordu. Bazı temsilci taleplerinde otomatik takip sürüyordu. | Türkçe liste ekleri, birleşik kanal retleri ve Türkçe/İngilizce temsilci istekleri ele alındı. Mevcut SQLite kayıtlarındaki eski mesaj ve saklanan son müşteri turu da yeni kanal kurallarıyla taranıyor. [İzin kuralları](../../../agent/core/acceptance.py) · [Devir](../../../agent/core/crm.py) |
| P2 | “Yes, I confirm this order” ifadesi aynı teklife açık onay verdiği halde kapanışı kaçırıyordu. | Tam ifadeyi kabul sözlüğüne ekledik. Koşul veya farklı eylem ekleyen mesajlar açık sipariş onayı sayılmıyor. [Onay denetimi](../../../agent/core/acceptance.py) |
| Final engeli · açık | İşçi Founder dışındaki biletleri işlemiyor. Altı persona doğru bilet veya uygunluk başvurusuna ulaşamıyor. Çalıştırıcı yalnızca dev türünü kabul ediyor. | Community akışı ile Student/Investor uygunluk akışları ayrı doğrulanmalı. Final türü için dev yardımcısına bağımlı olmayan onay kaydının kaynağı organizatörle test edilmeli. [İşçi seçimi](../../../agent/runtime/worker.py) · [Başlangıç ve onay](../../../agent/runtime/actor.py) |

SQLite, müşteri başına tek aktör ve deterministik yazma anahtarlarını koruduk. Kayıp onay yanıtı denemelerinde aynı anahtarla yalnızca bir sipariş oluştu. Bekleyen müşteri ve olumlu satış vakalarını birlikte puanlamak, herkese satmaya çalışan veya herkesi durduran bir değişikliğin skoru yükseltmesini önlüyor.

## Gerçek model örneklemi ve maliyet

Ana 100 vaka yerel dil algılamasıyla yürütüldü. Ayrıca altı kısa sentetik yanıtı gerçek GPT-6 Luna’ya gönderdik. Bir açık sipariş onayı, dört sipariş onayı vermeyen yanıt ve bir e-posta geçişi ölçüldü. Altısı da hedef davranışı karşıladı. Model, broşür isteyen yanıtı `offer_requested` olarak etiketledi. Bu örnekte ölçülen koşul sipariş onayı verilmemesiydi. 1.615 giriş ve 699 çıkış tokenı standart fiyatla yaklaşık **0,000511 USD** tutuyor. [Model çıktısı](luna.json) · [OpenAI fiyatları](https://developers.openai.com/api/docs/models/gpt-6-luna)

## Sonraki geliştirmede nasıl kullanılır?

1. Üretim davranışını değiştirirken önce gelişim grubunu `uv run python -m eval.persona_suite --split dev --compare eval/rounds/persona-review/reviewed.json` ile çalıştırın. Çıktı yeni geçen vakaları ve gerileyen alt kontrolleri gösterir.
2. `uv run pytest -q` 100 personayı da çalıştırır. Bilinen altı bilet açığı yalnızca beklenen kapsam kontrolü eksikse `xfail` görünür. Bu vakalardan birinde yanlış bilet siparişi gibi ek bir hata çıkarsa test kırılır.
3. Yeni bir canlı dev hatası görüldüğünde, sentetik müşteri girdisini ve beklenen sunucu sonucunu önce ayrı bir regresyon vakasına ekleyin. Düzeltmeyi ancak bu vaka ve mevcut kontroller doğru sonuç verdiğinde alın.

100 persona, 30 davranış veya arıza senaryosunu paylaşıyor. Aynı fixture ve sınırlı Founder akışı kullanıldığı için bu oran finalde beklenen satış yüzdesini ölçmez. Yeni biletler için ayrı, henüz incelenmemiş bir kontrol grubu gerekecek. Organizatörün canlı sandbox’ı ve gerçek müşteri modeliyle tam konuşma puanı bu turda ölçülmedi.
