# Kaynaklar ve izinler

[LICENSE](LICENSE) (MIT) yalnız bu projenin kendi kodu içindir. Kendi yazdığımız belge ve harita metinleri [CC BY-NC 4.0](LICENSE-CONTENT.md) ile verilir. Aşağıdakiler başkalarına aittir ve kendi izinleriyle gelir. Bu kurumların hiçbiri projeyi onaylamış ya da desteklemiş değildir.

## Depoda duran kitaplık, yazı tipi ve sınırlar

| Ne | Nerede | Sahibi | İzin |
|---|---|---|---|
| [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) 6.23.1 | `harita/kutuphane/` | MapLibre contributors | BSD-3-Clause, metni `harita/kutuphane/MAPLIBRE-LISANS.txt` |
| [Barlow ve Barlow Condensed](https://github.com/jpt/barlow) | `harita/yazi/` | The Barlow Project Authors | SIL Open Font License 1.1, metni `harita/yazi/BARLOW-LISANS.txt` |
| [world-atlas](https://github.com/topojson/world-atlas) 2.0.2, `countries-50m.json` | `kod/birlestir/cevre_ulkeler.json`, değiştirilmedi | Michael Bostock | ISC, metni aşağıda ve `kod/birlestir/WORLD-ATLAS-LISANS.txt` içinde. Üretilen siteye `veri/` altında girer |
| [Natural Earth](https://www.naturalearthdata.com/) 1:50m ülke sınırları | world-atlas dosyasının içindeki çizimler | Natural Earth | Kamu malı |

## Veri

Ham dosyalar depoda yok, yalnız künyeleri var. İzinlerin ayrıntısı [belgeler/1-izinler.txt](belgeler/1-izinler.txt) içinde. "Sorulacak" yazan verinin kendisi de özeti de izin netleşmeden yayımlanmaz. Bazı kurumların verisi izin verilmediği ya da izin beklendiği için yok.

| Kaynak | Ne için | İzin durumu |
|---|---|---|
| [FEWS NET](https://fews.net/) | Açlık düzeyi, bölge sınırları, fiyat | Kaynak gösterilir. Başka kurumların derlediği fiyat satırları hariç, onlar sorulacak |
| [WPdx](https://www.waterpointdata.org/) | Su noktaları | Kendi sayfası CC BY 4.0, HDX ise CC BY-SA diyor. Netleşene kadar BY-SA gibi davranılır |
| GRID3 | Su noktaları, Nijerya | Kaynak gösterilir. Sayfada yalnız 9. sorunun (Borno) cevabında ve veritabanında kullanılıyor, haritanın renklerine ve bölge karnelerine girmiyor |
| WFP gıda fiyatları | Fiyat | CC BY IGO, kaynak gösterilir |
| IPC | Açlık, ayrı katman | Yayımlanır, yalnız ticari olmayan kullanımla: [CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/), kaynak gösterilir, türevi aynı izinle paylaşılır. Sayfada kullanılmıyor, yalnız isteğe bağlı veritabanında ayrı katman. Haritanın renklerine ve bölge karnelerine girmiyor |
| OCHA il ve ilçe sınırları | Yayındaki il ve ilçe sınırları | Kaynak gösterilir |
| Copernicus, Kağıttaki Orman tabloları üzerinden | Kuraklık, yağış, sıcaklık | Değiştirilmiş Copernicus bilgisi içerir. Avrupa Komisyonu ile ECMWF bu kullanımdan sorumlu değildir |
| geoBoundaries | 7. sorunun hesabı ve veritabanında alan payı | İzni ülkeye göre değişiyor, sınırlar yayımlanmaz ve depoda yoktur. Veritabanının okuduğu öteki dört ülkenin sınır iznine bakılmadı. 7. sorudaki Uganda sınırı (6. sürüm, ADM2, 151 birim) kamu malı. geoBoundaries atıf ister: [Runfola ve ark. 2020](https://doi.org/10.1371/journal.pone.0231866) ya da [geoboundaries.org](https://www.geoboundaries.org/) bağlantısı |

## world-atlas izin metni (ISC)

```
Copyright 2013-2019 Michael Bostock

Permission to use, copy, modify, and/or distribute this software for any purpose
with or without fee is hereby granted, provided that the above copyright notice
and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND
FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS
OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER
TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF
THIS SOFTWARE.
```
