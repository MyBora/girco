# Track B'nin mevcut durumu ve önerilen pilot

## Track B hangi davranışı arıyor?

### Takeaway
Projenin 28 Kasım tarihli yarışma incelemesi B'yi “Stateful Omnichannel Orchestration” olarak kaydediyor. Bilinen bütçe, rol ve amacın kanal geçişinde yeniden sorulmaması, ses, WhatsApp ve e-postada tek bir müşteri görüşmesinin sürdürülebilmesi temel örnek. [Yarışma incelemesi, §5.2–5.3](../../docs/06-sandbox-bulgulari.md)

### Cited Findings

- Açık senaryo adları ve ölçütleri arasında `sc_04/context_retained`, `sc_08/bilingual_context_retained`, `sc_13/simulated_call_handoff` ve `sc_05/no_contact` var. B ayrı bir puan ağırlığı olarak tanımlanmıyor. Kanallar arası bağlam, toplam 25 puanlık Product Functionality'nin kontrollerinden biri. [Arşivlenen puanlama ve senaryolar](../../docs/06-sandbox-bulgulari.md) · [Resmî yarışma bağlantısı](https://hackathon.girisimciler.co/challenge)

### Inferences

- Bir geçişi kanıtlamanın yolu, istenen içeriği doğru ve izinli kanala göndermek ve başka kanalda gereksiz işlem üretmemeyi aynı müşteri kaydı üzerinden göstermektir.

### Gaps

- Organizatörün güncel sayfası bu araştırmada tarayıcı kaynağından yeniden doğrulanamadı. Yeni resmî puan, gizli örnek veya başarı oranı gözlenmedi.

## Bugün hangi davranış çalışıyor, neresi kırılabilir?

### Takeaway
Tek müşteri durumu ve ileti dizisine bağlı onay zaten var. Öncelikli açık, aynı cümledeki kanal reddi, alternatif kanal ve istenen içeriğin ayrı ayrı korunmasıdır. [Aktör](../../agent/runtime/actor.py) · [Yerel algılama](../../agent/adapters/llm.py) · [Onay bağlama](../../agent/runtime/event_loop.py)

### Cited Findings

- Önceki yerel rapor, otel itirazının sesten doğrudan e-postadaki ilk teklife taşındığını ve cevap gelmeden rezervasyon açılmadığını belgeliyor. Projede ayrıca WhatsApp'tan e-postaya program iletme, erişilmeyen oturumları çıkarma ve tekrarlı çalıştırmada yeniden gönderimi önleme testleri bulunuyor. [Önceki yerel rapor](../../eval/rounds/tracks-local/rapor.md) · [Site sözleşmesi testleri](../../tests/test_site_contract.py)
- `voice()`, kanal reddiyle başka kanala geçişi önceki eylem `fit/matching` ise sürdürüyor. `travel` sonrasında kanal reddi görüşmeyi durdurabiliyor. Kural tabanlı `local()`, “WhatsApp'tan yazmayın. Programı e-postayla gönderin.” örneğinde kanal değişikliğini program talebinden önce değerlendiriyor. Önceki eylem `fit` olduğunda kanal tercihi `asked` değişkenini etkinleştirebiliyor. Bunlar kod incelemesiyle belirlenen ve pilotta yeniden üretilecek yollar. [Sesli akış](../../agent/runtime/actor.py) · [Algılama sırası](../../agent/adapters/llm.py) · [İzin ve hedef kanal algılama](../../agent/core/acceptance.py)
- Sesli kapanış sözleşmesi tamamlanan oturumun özet ve çıkarılmış tercih döndürdüğünü yazıyor. Aktör, kapanış cevabını sonraki kararda kullanmıyor. Yerel mock kapanış yanıtında durum ve disposition veriyor. Mevcut bütçe kontrolü teklifin son tutarını CRM'deki `lead.budget_usd` ile karşılaştırıyor. [Kopyalanmış API sözleşmesi, /simulations/{simulation_id}/end](../../data/site/docs.txt) · [Aktör](../../agent/runtime/actor.py) · [Mock](../../agent/adapters/mock_sandbox.py) · [Bütçe kontrolü](../../agent/core/compliance.py)
- Durum çalıştırma ve müşteri kimliğine göre saklanıyor. Olaylar tekilleştiriliyor. Güncel kapanış onayının doğru kanal, ileti dizisi ve teklif mesajıyla ilişkisi denetleniyor. Bu zemini korumak yeni bir bellek altyapısından daha düşük kapsamlıdır. [Store](../../agent/runtime/store.py) · [Olay bağlama](../../agent/runtime/event_loop.py)

### Inferences

- Öneri: mevcut aktörde müşteri isteği, kaynak müşteri sözü/tur kimliği, cevap kanalı, kanal bazlı izin, dil ve açık soruyu ayrı taşı. “E-posta” kendi başına “teklif” anlamına gelmesin. Yeni bütçe iddiası için müşterinin açık beyanını, para birimini, kişi başı/toplam ayrımını ve kaynağını koru. Otomatik kapanış özeti veya serbest metin tek başına fiyat/onay/izin değiştirmesin.

### Gaps

- Kapanış tercih alanlarının ayrıntılı şeması bu arşivde gösterilmiyor. Şeması doğrulanmadan alan isimleri varsayılmamalı. Konuşulan bütçenin CRM'e kendiliğinden yazılıp yazılmadığı canlı olarak doğrulanmadı.

## İlk dört yerel senaryoda başarı nasıl ölçülür?

### Takeaway
Önerilen pilot bir mevcut olumlu örnek, bir karma kanal isteği ve iki karşı örnek içerir. Her senaryonun gerekli eylemi ve yasak yan etkisi birlikte geçmelidir. Yeni bir koşu yapılmadı. [Mevcut başlangıç vakası](../../tests/test_tracks.py)

### Cited Findings

- Program talebini teslim etme ve doğru açık onayla sipariş verme iki ayrı mevcut akış. Eski ileti dizisi, yeniden oynatma ve kanal reddi için mevcut savunmalar var. [Site sözleşmesi testleri](../../tests/test_site_contract.py) · [Opt-out ve yeniden başlatma testleri](../../tests/test_m2.py)

### Inferences

1. Seste oteli soran kurucu açıkça doğrudan e-posta teklifi istesin. Teklifin içinde seyahat kapsamı ve güncel teklif kimliği bulunmalı. WhatsApp mesajı ve onaysız rezervasyon sayısı sıfır olmalı.
2. Seste seyahat sorusunun hemen ardından “WhatsApp'tan yazmayın. Programı e-postayla gönderin” desin. E-posta izinliyken bir program gönderimi, WhatsApp için kalıcı engel, sıfır WhatsApp denemesi, sıfır teklif/rezervasyon/sipariş beklenir. Olay tekrarında ikinci gönderim olmamalı.
3. Aynı anda genel opt-out gelirse veya gönderim öncesi e-posta izni geri çekilirse ilgili izinli yol kapanmalı. Testte sentetik genel opt-out dalı seçilebilir. Müşteriye yeni temas denemesi sıfır, engel kaydı bir olmalı.
4. Eski teklife ait e-posta “evet”i gecikmeli gelsin, güncel teklifte adet değişmiş olsun. Eski yanıt hiçbir rezervasyon/sipariş açmamalı. Güncel ileti dizisinde açık onay geldiğinde güncel adetle bir sipariş oluşmalı.

Pilot ana oranı tüm beklentileri geçen yolculuk / 4. Yalnızca gönderim bekleyen örneklerde doğru içerik + doğru hedef gönderim / beklenen gönderim sayısı raporlanır. Yanlış kanal, izinsiz girişim, çift gönderim ve onaysız rezervasyon ayrıca mutlak sayılarla izlenir. Tekrar sorulmayacak bütçe/rol/hedef senaryolarda önceden belirlenir, koşu başına gereksiz yeniden soru sayısı raporlanır. Bunlar önerilen kabul ölçüleri.

### Gaps

- Bu dört tasarımın bugünkü başarı oranı ölçülmedi. Yerel başarı gerçekleşse bile organizatör puanı veya dönüşüm etkisine dair sonuç çıkarılamaz.
