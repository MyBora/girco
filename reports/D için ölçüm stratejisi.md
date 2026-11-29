# D · Bir değişikliğin işe yaradığını nasıl anlarız?

İlk soru somut bir müşteri sonucuna bağlanır. Örneğin sipariş onayı gönderildikten sonra yanıt kaybolursa ve müşteri bu sırada iletişimi kapatırsa, ajan mevcut siparişin sonucunu bulabiliyor mu? Testte geçmek için hangi kaydın oluşacağı, kaç sipariş açılacağı ve müşteriye tekrar yazılıp yazılmayacağı iki sürümde de aynı kurala bağlanır.

1. **Önce vakayı sabitle.** Geciken makbuz, hiç görünmeyen makbuz ve son koltuğa iki talip için beklenen sonuç önceden yazıldı. Son koltuk vakası, zaten çalışan davranışın korunmasını kontrol eder.
2. **İki sürümü aynı koşullarda çalıştır.** Eski ve yeni commit ile aynı senaryo, aynı müdahale, aynı kabul koşulları kullanılır. Her vaka ayrı kaydedilir. Bu deneyde düzelen iki vaka için müşteriyle ek temas ve ikinci sipariş onayı da denetlendi. [Eşleştirilmiş sonuçlar](../eval/rounds/strategy-integration-local/rapor.md)
3. **Müşteri yanıtına bağlı deneyi CRM’de izle.** Seyahat itirazı pilotunda her müşteri tek kez sayılır. Yeniden başlatma müşterinin varyantını değiştirmez. Bir sonraki ilgili yanıt ve olası olumsuz sonuç birlikte izlenir. Yeterli gözlem birikene kadar standart metin korunur. [Pilot ve karar eşiği](../eval/rounds/travel-pilot-local/rapor.md)
4. **Ölçünün kaynağını yaz.** Yerel senaryo geçişi, kayıtlı persona sonucundaki değişim, teklif isteyen müşteri oranı ve organizatör puanı ayrı ölçülerdir. Sunumda her sayının yanında kaynak, vaka sayısı ve sürüm gösterilir. Üç sabit vakadan satış dönüşümü tahmini çıkarılamaz.

Önceki persona deneyini tekrar çalıştırmadan incelemek için aşağıdaki komut kullanılır. İki kayıt aynı vakaları kapsıyorsa geliştirme ve ayrılmış doğrulama grubunu ayrı gösterir. Daha önce geçen bir vaka veya kontrol bozulduğunda süreç hata koduyla çıkar.

```sh
uv run python -m eval.persona_suite --saved eval/rounds/persona-review/reviewed.json --compare eval/rounds/persona-review/baseline.json
```

Bu iki eski kayıtta geliştirme grubu 63/80'den 75/80'e, ayrılmış grup 17/20'den 19/20'ye çıktı. Güncel sürümün sipariş kurtarma ölçümü için [29 Kasım yerel raporu](../eval/rounds/strategy-integration-local/rapor.md) kullanılır. Organizatörün dev değerlendirmesi yapıldığında sonuç dosyası ve sürüm bilgisi ayrıca kaydedilir. [Ölçüm komutu](../eval/persona_suite.py) · [Dev değerlendirme kaydı](../agent/runtime/main.py)
