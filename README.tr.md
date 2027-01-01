# Kör Nokta Haritası

Kenya, Etiyopya, Somali, Uganda ve Nijerya'da açlığın kriz düzeyinde olduğu, ortak su noktası kayıtlarının ise eski olduğu ya da hiç bulunmadığı yerlerin haritası.

### [Canlı haritayı aç](https://flyerfukas.github.io/blind-spot-map/)

[![Testler](https://github.com/FlyerFukas/blind-spot-map/actions/workflows/tests.yml/badge.svg)](https://github.com/FlyerFukas/blind-spot-map/actions/workflows/tests.yml) [![Kod lisansı: MIT](https://img.shields.io/badge/kod-MIT-blue)](LICENSE) [![Canlı harita](https://img.shields.io/badge/harita-canl%C4%B1-b5401f)](https://flyerfukas.github.io/blind-spot-map/) [![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25871405-blue)](https://doi.org/10.5281/zenodo.25871405)

[English](README.md)

[![Haritanın kısa kaydı: en yeni su kaydının yılına dizili 772 nokta, son üç yıl boş. Sonra harita, Somali ve hiç kaydı olmayan bir bölgenin karnesi](images/demo-en.gif)](https://flyerfukas.github.io/blind-spot-map/)

| 2.589 | 772 | 0 |
|:---:|:---:|:---:|
| beş ülkede bölge | bölgede açlık kriz düzeyinde | bölgede son 3 yıldan WPdx kaydı var (bu 772'nin içinde) |

Bu 772 bölgede yaklaşık 61 milyon kişi yaşıyor. Bu, orada yaşayan herkestir, aç olanların sayısı değildir.

Açlık: FEWS NET, Ekim 2026. Su noktaları: WPdx, ölçü günü 30 Aralık 2026. Nüfus: GHS-POP, 2025 tahmini.

## Bunu neden yaptım

IBM'in yapay zeka ajanları kursunu, kendi projelerimden öğrendiklerimi daha resmi bir temele oturtmak ve iyi bilmediğim ajanları öğrenmek için aldım. Yapay zekayla insanlara faydalı işlerin nasıl yapılacağını da öğrenmek istiyordum.

Açlığı ve suyu seçtim, çünkü teknoloji, yapay zeka sistemleri ve robotlar gelişse de açlık ve susuzluk sürüyor. Bu haritayla bu soruna dikkat çekmek istiyorum.

## Ne gösteriyor

Harita her bölge için iki bilgiyi yan yana koyar: açlığın düzeyi ve su noktası kayıtlarının yaşı. Açlığın kriz düzeyinde olduğu, kaydın ise eski olduğu ya da hiç bulunmadığı yere **kör nokta** diyoruz.

WPdx, su noktalarının ortak ve açık veritabanı. Krizdeki 772 bölgenin 488'i için hiç kaydı yok, bunların 166'sı Somali'de.

**Nerede üst üste geliyor?** Krizdeki 772 bölgenin 388'inde Ekim 2025 ile Eylül 2026 arası ağır kurak geçti. Bunların 236'sında WPdx'te hiç su kaydı yok ve buralarda yaklaşık 17 milyon kişi yaşıyor. 236 bölgenin 108'i Somali'de. Nijerya bu sayıda yok, çünkü kuraklık değerleri bağımsız yağış verisiyle uyuşmuyor. Bölge karnesi açlığı, kuraklığı, kaydı ve nüfusu bir arada gösterir.

**Krizdeki bölgelerin kaydı daha mı geride?** Genel olarak evet: son 10 yıldan kaydı olanların payı krizde yüzde 18, ötekilerde yüzde 33. Fark Kenya, Uganda ve Nijerya'da görülüyor, Etiyopya'da durum tersine. Bunu kendi R paketlerimizden ikisiyle sınadık, [categorical-data-analysis](https://github.com/FlyerFukas/categorical-data-analysis) ve [nonparametric-tests](https://github.com/FlyerFukas/nonparametric-tests): [betik](kod/cozumleme/kiyas.R), [sonuç](kod/cozumleme/sonuc.txt). Somali sayılmazsa oranlar yüzde 22 ve 34 olur. Bu sonuç, birinin ötekine yol açtığını göstermez.

## Ne gösteremez

- **Susuzluğu göstermez**, kaydın yaşını gösterir. Kayıt olmaması su yok demek değildir. Taze kayıt da suyun bugün aktığını göstermez.
- Su için yalnız WPdx'e bakar. Bazı kurumların verisi izin verilmediği ya da izin beklendiği için yok.
- Kuraklık değeri (SPEI-12) ürün kaybını ölçmez. İlçelerden geldiği için Etiyopya'da kabadır, Nijerya için değer verilmiyor.
- Açlığın nedenini ve kaç kişinin aç olduğunu söylemez, gelecek için tahmin yapmaz.
- Nüfus sayım değil tahmindir. 25 kilometrekareden küçük bölgelerde, çoğu kasaba, güvenilir değildir.
- Yardımın nereye gideceğine tek başına karar vermek için kullanılamaz.

Tamamı: [sınırlılıklar](belgeler/6-sinirliliklar.txt), [verinin bilinen kusurları](belgeler/3-veri-kusurlari.txt).

## Nasıl çalışır

```mermaid
flowchart TD
    F["FEWS NET<br/>açlık düzeyi, bölge sınırları"] --> D
    W["WPdx<br/>su noktaları"] --> D
    G["GHS-POP<br/>nüfus ızgarası"] --> D
    K["Copernicus<br/>kuraklık, SPEI-12"] --> D
    D["İndir ve denetle<br/>her dosyanın künyesi tutulur"]
    D --> J["Birleştir<br/>bölge başına su noktası ve nüfus"]
    J --> C{"Sayılar ölçülenle<br/>tutuyor mu?"}
    C -- evet --> M["Harita, tablo, GeoJSON"]
    C -- hayır --> S["Üretim durur"]
    D -. isteğe bağlı .-> T["Temizle, fiyat ve IPC de eklenir<br/>kurallar ve testler SQL'de"]
    T -.-> P[("PostgreSQL + PostGIS")]
    P -.-> A["Ajan ekibi<br/>deneysel"]
```

Harita durağan bir sitedir. Noktalı yol isteğe bağlıdır: kendi bilgisayarında kurabileceğin bir veritabanı ve onun hakkında soru cevaplayan bir ajan ekibi. **Ajanlar deneysel, sınavda 40 sorudan 10'unu bildi**, harita onları kullanmaz. [Ajan ekibi](ajanlar/README.tr.md) · [Kullanılan araçlar, İngilizce](BUILT_WITH.md)

## Üzerine ekle

- **Veriyi kullan.** Sütun adları İngilizce tek bir [CSV](https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.csv) ya da [GeoJSON](https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.geojson). Tarayıcıda denemek için [örnek defteri Colab'da aç](https://colab.research.google.com/github/FlyerFukas/blind-spot-map/blob/main/examples/first-look.ipynb) (İngilizce).
- **Siteyi değiştir.** [Metin](DEVELOPERS.md#change-the-text), [renk](DEVELOPERS.md#change-colours-and-layout) ve [tazelik sınırı](DEVELOPERS.md#change-the-freshness-limit) için kısa tarifler var.
- **Yeni ülke ekle.** FEWS NET açlık verisi olan ülkelerde çalışır. [Adımlar](DEVELOPERS.md#add-a-country)

Hangi dosyanın ne yaptığı ve tarifler [DEVELOPERS.md](DEVELOPERS.md) içinde (İngilizce).

## Hızlı başlangıç

Python 3.12 ya da üstü yeter, paket ya da anahtar gerekmez:

```
git clone https://github.com/FlyerFukas/blind-spot-map.git
cd blind-spot-map
python -X utf8 kod/birlestir/uret.py --ac
```

Tarayıcı kendiliğinden açılır: http://localhost:8765/. Kapatmak için Ctrl+C. Siteyi ham veriden yeniden üretmek için: [kurulum](belgeler/4-kurulum.md).

## Katkı

Düzeltme, çeviri, kod ve fikir gönderebilirsin, Türkçe de yazabilirsin. Yolu [CONTRIBUTING.md](CONTRIBUTING.md) anlatıyor, başlamak için [kolay işler](../../issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) ve [yol haritası](ROADMAP.md) var (İngilizce). Bu yerlerden birini tanıyorsan ve haritada yanlış bir şey görüyorsan [bildirmen](../../issues/new/choose) çok işe yarar.

## Kaynaklar ve izinler

- **Kod:** [MIT](LICENSE).
- **Kendi yazdığımız belge ve harita metinleri:** [CC BY-NC 4.0](LICENSE-CONTENT.md). Kaynak gösterilir, ticari kullanılmaz.
- **Veri** bu iki iznin dışındadır, her kaynak kendi izniyle gelir:
  - Açlık düzeyi ve bölge sınırları: [FEWS NET](https://fews.net/).
  - Su noktaları: [WPdx](https://www.waterpointdata.org/). CC BY-SA 4.0 gibi davranılır, türevi aynı izinle paylaşılır.
  - Nüfus: [GHS-POP R2023A](https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE), 2025 tahmini, Avrupa Komisyonu Ortak Araştırma Merkezi, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Izgarayı bölgelere topladık, yani veri değiştirildi.
  - [IPC](https://www.ipcinfo.org/) analizleri, sayfada değil, yalnız isteğe bağlı veritabanında: yalnız ticari olmayan kullanım, [CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/).
  - Gıda fiyatları: FEWS NET ve WFP. İlçe sınırları: OCHA ve [geoBoundaries](https://www.geoboundaries.org/). Nijerya'daki su noktaları, tek bir soruda: GRID3.
  - Kuraklık: Copernicus'un ERA5-Drought verisinden türetildi, geoBoundaries ilçe sınırlarıyla bölgelere biz aktardık. Etiyopya sınırları Open Africa ve Code for Ethiopia'dan, izni ODbL 1.0. Değiştirilmiş Copernicus bilgisi içerir. Avrupa Komisyonu ile ECMWF bu kullanımdan sorumlu değildir.

Tam liste: [kaynaklar](KAYNAKLAR.md), [izinler](belgeler/1-izinler.txt), [nasıl kaynak gösterilir](belgeler/2-kaynak-gosterimi.txt). Bu kurumların hiçbiri projeyi onaylamış ya da desteklemiş değildir. Haritaya atıf için: [CITATION.cff](CITATION.cff).
