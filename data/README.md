# data/

| Dosya | Kaynak | Not |
|---|---|---|
| `seed/seed.json` | `hackathon.girisimciler.co` sayfalarına gömülü seed verisi ("canlı API · iş sürümü 1"), 28 Kasım 2026 | Etkinlik, 4 bilet, 2 kampanya, program, görüşme slotları, politikalar, 12 SSS. Takım ve run kimlikleri çıkarıldı. |
| `seed/leads.json` | Aynı seed'in `leads` dizisi | 24 sentetik lead (`@example.test`, maskeli telefon). `details: "$undefined"` değerleri `null` yapıldı. |
| `site/docs.txt` | `/docs` sayfasının metin hâli | 63 uç noktanın sözleşmesi; makine okunur sürüm `/api/v1/openapi.json` |
| `site/openapi-examples.json` | [Organizatörün OpenAPI dosyası](https://hackathon.girisimciler.co/api/v1/openapi.json), API 1.0.0 | Kimlik, run durumu, sesli oturum açılışı, teklif, mesaj, hold ve sipariş için yayımlanmış yedi örnek yanıt. `…` örnek kimliği gösterir. Tarihler örnek run saatine aittir. |

**Uyarılar:**
- **Doğruluk kaynağı API'dir.** Envanter, kampanya geçerliliği ve iş sürümü run saatiyle değişir. Ajan fiyatı ve envanteri her zaman canlı API'den okur. Bu dosyalar yalnızca sahte sandbox, simülatör ve testler içindir.
- Tüm kişiler ve veriler sentetiktir. Gerçek kişisel veri yoktur ve eklenmemelidir.
