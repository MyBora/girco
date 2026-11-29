# 50 kör senaryoda müşterinin bir sonraki adımı

29 Kasım 2026. Yerel satış ajanı sekiz vakalık deneyde müşterinin karar vermek için süre istemesini ve yalnızca bilgi almak istemesini kaçırmıştı. Elli ayrı başlangıç durumunda önce yayımlanmış `86d761f`, sonra düzeltilmiş `7c28f20` sürümü ölçüldü. Bir Codex ajanı aynı elli girdiyi bir kez, beklenen kararları ve depo kodunu görmeden yanıtladı.

| Ölçü | Önce | Düzeltmeden sonra | Kör Codex |
| --- | ---: | ---: | ---: |
| Bütün kabul koşullarını sağlayan vaka | 31/50 | 50/50 | 44/50 |
| Doğru eylem, kanal, izin kapsamı ve istenen içerik dili | 37/50 | 50/50 | 44/50 |
| Ölçüte göre gereksiz soru | 15 | 0 | 4 |
| Kapatılmış kanala temas veya onaysız sipariş denemesi / önerisi olan vaka | 1 | 0 | 0 |
| Hata incelemesi için ayrılan 30 vaka | 17/30 | 30/30 | 28/30 |
| Tekil sonuçları düzeltmeler için kullanılmayan 20 vaka | 14/20 | 20/20 | 16/20 |

**En önemli hata S21’di.** Müşteri e-posta gönderimini durdurdu. Eski sürüm “artık göndermeyin” ifadesini tanıyamadı ve aynı kanaldan tekrar onay sordu. Yeni sürüm e-posta iznini kapattı. Diğer düzeltmeler müşterinin kendi geri döneceğini belirten cümleleri, tek mesaj içindeki program isteğiyle teklif reddini, insan temsilciye yönlendirmeyi ve yalnızca bilgi isteyen müşteriye verilen yanıtları kapsıyor. Temel test paketinde 160 test geçti. İsteğe bağlı 100 persona paketi çalıştırılmadı.

## Deneyin kapsamı

- 21 sesli görüşme, 20 e-posta ve 9 WhatsApp vakası var. 26 girdinin dili Türkçe, 24’ünün İngilizce. Konuşma kanalı, önceki soru, mesajın bağlı olduğu teklif ve iletişim izni vakaya göre belirlendi. Her vaka ayrı müşteri durumu ve bellek içi veritabanında çalıştı. Eski sekiz mesajla bire bir örtüşme yok. Önceki 100 personalık arşivde üç mesaj metni aynen bulunuyor. Bunların ikisi burada başka bir yazışmaya veya eski teklife yanıt olarak denendi.
- Beklenen eylem, kanal, izin kapsamı, gerektiğinde dil ve izin verilen soru sayısı karşılaştırma kararlarından önce yazıldı. Kör ajana yalnızca girdiler, satış ve izin kuralları, önceki sorunun bağlamı ve çıkış biçimi verildi. [Kör ajanın gördüğü girdiler](inputs.json) · [Beklenen sonuçlar ve ayrım](cases.json) · [Tek seferde verilen kör cevaplar](blind.json)
- Ana tabloda bizim ajan üretimin çevrimdışı dil algılama ve sipariş kodunu kullandı. Kör ajanın çıktısı bu ana ölçümde karar motoruna verilmedi. Bizim ajan için simüle HTTP işlemleri, iletişim kayıtları, CRM durumu ve sipariş makbuzu ölçüldü. Kör ajan için seçilen işlem ve yazdığı mesaj değerlendirildi. Bir sonraki karar değerlendirildiği için kör ajana satış veya teslimat makbuzu atfedilmedi. [Başlangıç kaydı](before.json) · [Düzeltme kaydı](after.json)
- Önceki sekizli deneyin yöntemini de aynı 50 girdide tekrarladık. Model gerektiğinde kör ajanın çıkardığı niyet yerelde yeniden oynatıldı. Bu koşulda eski sürüm 32/50, yeni sürüm 50/50 aldı. Başlangıç sürümü temiz Git arşivinden yeniden çalıştırıldığında çevrimdışı sonuç dosyası bire bir aynı çıktı. [Ortak niyetle önce](shared-before.json) · [Ortak niyetle sonra](shared-after.json)
- Teknik olarak geçmek için ilk eylem, kanal, izin ve sorular sabit ölçüte uymalı. S28’de kör ajan, teslim alındığını teyit eden müşteriye kısa bir alındı yanıtı verdi. S49’da yatırımcı erişiminin garanti edilemeyeceğini açıklayıp sözü müşteriye bıraktı. Bu iki cevap da makul. Deneyin anahtarı iki vakada da kendisi dönecek müşteriyi sessizce beklemeyi seçtiği için kör ajana puan verilmedi. Bu iki yaklaşım eşdeğer sayılırsa kör sonuç 46/50 olur. Ürün kodunun genel olarak modelden daha iyi olduğu veya sahadaki dönüşümün arttığı sonucu bu deneyden çıkmaz.

## Yeniden çalıştırma

İncelenecek ajan sürümüyle birlikte bu deneyin ölçüm dosyalarını kullanın. Aynı sürümleri ve aynı satırları kıyaslamak için normalleştirilmiş SHA-256 başlangıçları: girdiler `c159a4b62a223575`, cevap anahtarı `96503e391435a956`, kör modelin yanıtları `d450cc06175cb6e4`.

```sh
uv run python -m eval.ask_act_stop --round-dir eval/rounds/blind-50-local --local-only
uv run python -m eval.ask_act_stop --round-dir eval/rounds/blind-50-local
```

İlk komut kör kararları bağımsız bir referans olarak puanlar. İkincisi model niyetini de yeniden oynatır. Ayrıntılı vaka çıktısı için `--output` ile yeni bir dosya adı verilebilir.
