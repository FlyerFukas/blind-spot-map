<!-- Kapak. Geniş, yaklaşık 1600x800 -->
[![Kör Nokta Haritası: her nokta açlığın kriz düzeyinde olduğu bir bölge, en yeni su noktası kaydının yılına dizili. Son üç yıl boş](images/map-en.png)](https://flyerfukas.github.io/blind-spot-map/)

# Kör Nokta Haritası

Kenya, Etiyopya, Somali, Uganda ve Nijerya'da açlığın kriz düzeyinde olduğu, ortak su noktası kayıtlarının ise eski olduğu ya da hiç bulunmadığı yerlerin haritası.

### [Canlı haritayı aç](https://flyerfukas.github.io/blind-spot-map/)

[![Testler](https://github.com/FlyerFukas/blind-spot-map/actions/workflows/tests.yml/badge.svg)](https://github.com/FlyerFukas/blind-spot-map/actions/workflows/tests.yml) [![Kod lisansı: MIT](https://img.shields.io/badge/kod-MIT-blue)](LICENSE) [![Canlı harita](https://img.shields.io/badge/harita-canl%C4%B1-b5401f)](https://flyerfukas.github.io/blind-spot-map/)

[English](README.md)

| 2.589 | 772 | 0 |
|:---:|:---:|:---:|
| beş ülkede bölge | bölgede açlık kriz düzeyinde | bölgede son 3 yıldan WPdx kaydı var (bu 772'nin içinde) |

Bu 772 bölgede yaklaşık 61 milyon kişi yaşıyor. Bu, orada yaşayan herkestir, aç olanların sayısı değildir.

Açlık: FEWS NET, Ekim 2026. Su noktaları: WPdx, ölçü günü 30 Aralık 2026. Nüfus: GHS-POP, 2025 tahmini.

<p align="center">
  <img src="images/area-card-en.png" width="70%" alt="Haritada açılmış bir bölge: karnesinde açlık düzeyi, orada yaşayan kişi sayısı ve WPdx'te bulunan su noktası kayıtları var">
  <img src="images/phone-en.png" width="22%" alt="Aynı haritanın telefondaki görünümü">
</p>

## Ne gösteriyor

Harita her bölge için iki bilgiyi yan yana koyar: açlığın düzeyi ve su noktası kayıtlarının yaşı. Orada yaklaşık kaç kişinin yaşadığını da yazar. Açlığın kriz düzeyinde olduğu, kaydın ise eski olduğu ya da hiç bulunmadığı yere **kör nokta** diyoruz.

WPdx, su noktalarının ortak ve açık veritabanı. Krizdeki 772 bölgenin hiçbiri için son üç yıldan kaydı yok, 488'i için hiç kaydı yok. Bu 488 bölgenin 166'sı Somali'de, WPdx'te Somali'den hiç kayıt yok.

Bir bölgeye tıklayınca karnesi açılır. Hepsi [tablo](docs/indir/blind-spot-regions.csv) ya da [GeoJSON](docs/indir/blind-spot-regions.geojson) olarak indirilebilir. Yanlış bulursan [bildir](../../issues/new/choose).

## Ne gösteremez

- **Susuzluğu ya da kuraklığı göstermez**, kaydın yaşını gösterir. Kayıt olmaması su yok demek değildir. Taze kayıt da suyun bugün aktığını göstermez.
- Su için yalnız WPdx'e bakar. Bazı kurumların verisi izin verilmediği ya da izin beklendiği için yok.
- Açlığın nedenini ve kaç kişinin aç olduğunu söylemez, gelecek için tahmin yapmaz.
- Nüfus sayım değil tahmindir. 25 kilometrekareden küçük bölgelerde, çoğu kasaba, güvenilir değildir.
- Yardımın nereye gideceğine tek başına karar vermek için kullanılamaz.

Tamamı: [sınırlılıklar](belgeler/6-sinirliliklar.txt), [verinin bilinen kusurları](belgeler/3-veri-kusurlari.txt).

## Nasıl çalışır

Haritanın ve ajanların arkasındaki araçlar, yöntemler ve koddaki yerleri [BUILT_WITH.md](BUILT_WITH.md) içinde (İngilizce).

### Kaynaktan haritaya

```mermaid
flowchart TD
    F["FEWS NET<br/>açlık düzeyi, bölge sınırları"] --> D
    W["WPdx<br/>su noktaları"] --> D
    G["GHS-POP<br/>nüfus ızgarası"] --> D
    D["İndir ve denetle<br/>her dosyanın künyesi tutulur"]
    D --> J["Birleştir<br/>bölge başına su noktası ve nüfus"]
    J --> C{"Sayılar ölçülenle<br/>tutuyor mu?"}
    C -- evet --> M["Harita, tablo, GeoJSON"]
    C -- hayır --> S["Üretim durur"]
    D -. isteğe bağlı .-> T["Temizle, fiyat ve IPC de eklenir<br/>kurallar ve testler SQL'de"]
    T -.-> P[("PostgreSQL + PostGIS")]
    P -.-> A["Ajan ekibi<br/>deneysel"]
```

Harita durağan bir sitedir, sunucu ya da veritabanı istemez. Noktalı yol ayrıdır: veriyi SQL ile sorgulamak için kendi bilgisayarında kurabileceğin PostGIS veritabanı ve ondan okuyan ajan ekibi.

### Ajan ekibi (deneysel, 40 soruda 10 doğru)

`ajanlar/` içinde, veritabanına Türkçe sorulan soruları cevaplayan küçük bir ajan ekibi var. **İlk sınavını geçemedi: 40 sorudan 10'unu bildi.** Bir deneme olarak bak. Harita onu kullanmaz.

```mermaid
flowchart TD
    Q["Sorun"] --> R["Yönlendirici<br/>veride mi, belgede mi?"]
    R --> V["Veri denetçisi<br/>ne kadar eski, nerede yok?"]
    V -- veri --> S["SQL ajanı<br/>tek okuma sorgusu, kod denetler"]
    V -- belge --> B["Belge ajanı<br/>dayandığı cümleyi gösterir"]
    V -- "veri söyleyemez" --> N["Bunu söyler"]
    S --> Y["Yazar"]
    B --> Y
    N --> Y
    Y --> E["Eleştirmen<br/>cevabı kanıtla karşılaştırır"]
    E -- "düzelt, en çok iki tur" --> Y
    E --> H{"Onaylıyor musun?"}
    H -- evet --> O["Çıktı dosyasına yazılır"]
    H -- hayır --> X["Yazılmaz"]
```

[LangGraph](https://github.com/langchain-ai/langgraph) ile kuruldu, modeller [Ollama](https://ollama.com/) ile kendi bilgisayarında çalışır. Soru dışarı gitmez, API anahtarı gerekmez. [Kurmak için](#ajan-ekibini-dene).

## Üzerine ekle

- **Veriyi kullan.** Sütun adları İngilizce tek bir [CSV](https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.csv) ya da [GeoJSON](https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.geojson), kurulum istemez.
- **Siteyi değiştir.** Metin, renk ve tazelik sınırı için kısa tarifler var. Stil değişikliği ham veri indirmeden denenir.
- **Yeni ülke ekle.** FEWS NET açlık verisi olan ülkelerde çalışır.

Tarifler ve hangi dosyanın ne yaptığı [DEVELOPERS.md](DEVELOPERS.md) içinde (İngilizce). Katkı göndermek için [CONTRIBUTING.md](CONTRIBUTING.md), başlamak için [kolay işler](../../issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).

## Hızlı başlangıç

Hazır site `docs/` içinde. Python 3.12 ya da üstü yeter, paket, veri indirme ya da anahtar gerekmez:

```
git clone https://github.com/FlyerFukas/blind-spot-map.git
cd blind-spot-map
python -X utf8 kod/birlestir/uret.py --ac
```

Tarayıcı kendiliğinden açılır: http://localhost:8765/ (İngilizcesi http://localhost:8765/en/). Kapatmak için Ctrl+C. HTML dosyasına çift tıklamak yetmez, sayfa bir sunucudan açılmalıdır.

Siteyi ham veriden yeniden üretmek için paketler ve yaklaşık 1,2 GB boş disk de gerekir. Adım adım: [kurulum](belgeler/4-kurulum.md).

## Ajan ekibini dene

Ekip, yayımlanmayan ayrı bir soru takımıyla sınanıyor. Sorular açık olsa ekip onlara göre ayarlanabilirdi. İlk sınav, 31 Aralık 2026:

| Sorular | Doğru | Geçme sınırı |
|---|---|---|
| Cevabı veride olan | 4/20 | 17 |
| Verinin cevaplayamayacağı | 4/10 | 9 |
| Bilerek bozulmuş veri | 2/10 | 9 |

Model küçük, yanlış şeyi sayan bir sorgu yazabilir. Her cevabın altındaki notu ve kaynağı oku, sayıyı kullanmadan önce kontrol et.

<details>
<summary><b>Kurulum</b></summary>

Python 3.11 ya da üstü, Ollama ve kurulmuş veritabanı gerekir ([kurulum](belgeler/4-kurulum.md), 6. adım). PowerShell'de:

```
cd ajanlar
python -m venv .venv-ajan
.venv-ajan\Scripts\python -m pip install -r requirements.txt -c requirements-kilit.txt
ollama pull qwen3.5:4b
.\sor.bat "Turkana'da en son su kaydı ne zaman?"
```

Modelin adı `ajanlar/ayar.toml` içinde. Veritabanı kurulu değilse veri soruları nedenini yazıp durur.

**Belge soruları**, metinleri kendin ekleyene kadar kapalıdır. `ajanlar/belge/izinler.txt` her kılavuzun adresini, iznini ve dosya biçimini yazar. Ekledikten sonra `ollama pull bge-m3` ve `.venv-ajan\Scripts\python belge_dizini_kur.py` çalıştırılır.

</details>

## Ne nerede

| Klasör | İçinde ne var |
|---|---|
| `docs/` | Üretilmiş site |
| `harita/` | Sitenin kaynağı: kalıp, stil, JavaScript, iki dilde bütün metin |
| `kod/indir/` | Ham veriyi indirir, her dosyanın yanına künye yazar |
| `kod/birlestir/` | Açlık bölgelerini su noktaları ve nüfusla birleştirir, siteyi üretir |
| `kod/temizle/`, `kod/veritabani/` | İsteğe bağlı PostgreSQL/PostGIS veritabanı: temizleme kuralları, tablolar ve görünümler |
| `ayar/` | Ülke, kaynak ve yayın ayarları |
| `ajanlar/` | İsteğe bağlı ajan ekibi, veritabanına sorulan soruları cevaplar |
| `sorular/` | Sayfadaki sorular, cevapları ve cevapların sınırı |
| `veri/` | Yalnız künyeler. Ham dosyalar depoda yok |
| `belgeler/` | Belgeler |
| `test/` | Testler |

## Durum

| Parça | Hali |
|---|---|
| Türkçe ve İngilizce harita, indirilen tablo ve GeoJSON | Çalışıyor |
| Denetimli indiriciler | Çalışıyor. İklim hariç: o tablolar burada yayımlanmayan ayrı bir projeden kopyalanıyor |
| PostgreSQL/PostGIS veritabanı | Açık kaynaklarla Docker'da kurulabiliyor, yalnız Windows'ta denendi. Kuraklık, su fiyatı ve yayın izni olmayan kaynaklar boş kalır. [Adımlar](belgeler/4-kurulum.md) |
| Soru cevaplayan ajan ekibi (LangGraph, Ollama ile yerel modeller) | Deneysel: çalışıyor ama sınavda 40 sorudan 10'unu bildi, yalnız Windows'ta denendi. [Nasıl çalışır](#nasıl-çalışır) |
| Aylık otomatik güncelleme | Başlanmadı |

Sıradaki işler: [ROADMAP.md](ROADMAP.md) (İngilizce).

## Katkı

Düzeltme, çeviri, kod ve yeni fikir gönderebilirsin. Yolu [CONTRIBUTING.md](CONTRIBUTING.md) anlatıyor (İngilizce). Issue ve PR'ı Türkçe de yazabilirsin. Bu yerlerden birini tanıyorsan ve haritada yanlış bir şey görüyorsan [bildirmen](../../issues/new/choose) çok işe yarar.

## Kaynaklar ve izinler

- **Kod:** [MIT](LICENSE).
- **Kendi yazdığımız belge ve harita metinleri:** [CC BY-NC 4.0](LICENSE-CONTENT.md). Kaynak gösterilir, ticari kullanılmaz.
- **Veri** bu iki iznin dışındadır, her kaynak kendi izniyle gelir:
  - Açlık düzeyi ve bölge sınırları: [FEWS NET](https://fews.net/).
  - Su noktaları: [WPdx](https://www.waterpointdata.org/). CC BY-SA 4.0 gibi davranılır, türevi aynı izinle paylaşılır.
  - Nüfus: [GHS-POP R2023A](https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE), 2025 tahmini, Avrupa Komisyonu Ortak Araştırma Merkezi, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Izgarayı bölgelere topladık, yani veri değiştirildi.
  - [IPC](https://www.ipcinfo.org/) analizleri, sayfada değil, yalnız isteğe bağlı veritabanında: yalnız ticari olmayan kullanım, [CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/).
  - Gıda fiyatları: FEWS NET ve WFP. İlçe sınırları: OCHA ve [geoBoundaries](https://www.geoboundaries.org/). Nijerya'daki su noktaları, tek bir soruda: GRID3.
  - Kuraklık: değiştirilmiş Copernicus bilgisi içerir. Avrupa Komisyonu ile ECMWF bu kullanımdan sorumlu değildir.

Tam liste: [kaynaklar](KAYNAKLAR.md), [izinler](belgeler/1-izinler.txt), [nasıl kaynak gösterilir](belgeler/2-kaynak-gosterimi.txt). Bu kurumların hiçbiri projeyi onaylamış ya da desteklemiş değildir. Haritaya atıf için: [CITATION.cff](CITATION.cff).
