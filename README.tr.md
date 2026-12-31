# Kör Nokta Haritası

[English](README.md)

Afrika'da beş ülkede (Kenya, Etiyopya, Somali, Uganda, Nijerya) iki bilgiyi yan yana koyan bir harita: bir bölgede açlığın düzeyi ve oradaki su noktası kayıtlarının yaşı. Açlığın kriz düzeyinde olduğu, kaydın ise eski olduğu ya da hiç bulunmadığı yere **kör nokta** diyoruz.

![Harita: solda sayılar, sağda açlık düzeyine ve kaydın yaşına göre boyanmış beş ülke](images/map-en.png)

Ekim 2026'da 2.589 bölgenin 772'sinde açlık kriz düzeyindeydi. Ortak su noktası veritabanı WPdx'te bu 772 bölgenin hiçbiri için son üç yıldan kayıt yok, 488'i için hiç kayıt yok (ölçü günü 30 Aralık 2026). Bu 488 bölgenin 166'sı Somali'de, WPdx'te Somali'den hiç kayıt yok.

İlk sürüm, 31 Aralık 2026. Yanlış bulursan [bildir](../../issues/new/choose).

## Ne gösteremez

- **Susuzluğu ya da kuraklığı göstermez**, kaydın yaşını gösterir. Kayıt olmaması su yok demek değildir. Taze kayıt da suyun bugün aktığını göstermez.
- Su için yalnız WPdx'e bakar. Bazı kurumların verisi izin verilmediği ya da izin beklendiği için yok.
- Açlığın nedenini ve kaç kişinin aç olduğunu söylemez, gelecek için tahmin yapmaz.
- Yardımın nereye gideceğine tek başına karar vermek için kullanılamaz.

Tamamı: [sınırlılıklar](belgeler/6-sinirliliklar.txt), [verinin bilinen kusurları](belgeler/3-veri-kusurlari.txt).

## Hızlı başlangıç

Hazır site `docs/` içinde. Python 3.12 ya da üstü yeter, paket, veri indirme ya da anahtar gerekmez:

```
git clone https://github.com/FlyerFukas/blind-spot-map.git
cd blind-spot-map
python -X utf8 kod/birlestir/uret.py --ac
```

Tarayıcı kendiliğinden açılır: http://localhost:8765/ (İngilizcesi http://localhost:8765/en/). Kapatmak için Ctrl+C. HTML dosyasına çift tıklamak yetmez, sayfa bir sunucudan açılmalıdır.

Siteyi ham veriden yeniden üretmek için paketler ve yaklaşık 0,5 GB boş disk de gerekir. Adım adım: [kurulum](belgeler/4-kurulum.md).

## Veriye soru sor: ajan ekibi

`ajanlar/` içinde, veritabanına Türkçe sorulan soruları cevaplayan küçük bir ajan ekibi var. [LangGraph](https://github.com/langchain-ai/langgraph) ile kuruldu, modeller [Ollama](https://ollama.com/) ile kendi bilgisayarında çalışır. Soru dışarı gitmez, API anahtarı gerekmez.

Soru şu adımlardan geçer:

1. **Yönlendirici** cevabın veride mi belgede mi aranacağına karar verir.
2. **Veri denetçisi** her soruda çalışır. Verinin ne kadar eski olduğunu, nerede hiç bulunmadığını söyler, verinin söyleyemeyeceği soruyu durdurur.
3. **SQL ajanı** tek bir okuma sorgusu yazar. Sorguyu çalışmadan önce kod denetler, veritabanı kullanıcısı da yalnız okuyabilir.
4. **Belge ajanı** kılavuzlarda arar ve dayandığı cümleyi gösterir. Kılavuzlar bu depoda yok, aşağıda anlatılıyor.
5. **Yazar ve eleştirmen:** biri cevabı yazar, öteki kanıtla karşılaştırır, en çok iki tur.
6. **Sen** onaylarsın. `evet` yazmadan hiçbir cevap çıktı dosyasına girmez.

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

**Yanılabilir.** Model küçük, yanlış şeyi sayan bir sorgu yazabilir. Her cevabın altındaki notu ve kaynağı oku, sayıyı kullanmadan önce kontrol et.

**Ne kadar doğru?** Ekip, yayımlanmayan ayrı bir soru takımıyla sınanıyor. Sorular açık olsa ekip onlara göre ayarlanabilirdi. İlk sınav 31 Aralık 2026'da yapıldı ve **ekip geçemedi: 40 sorudan 10'u doğru.**

| Sorular | Doğru | Geçme sınırı |
|---|---|---|
| Cevabı veride olan | 4/20 | 17 |
| Verinin cevaplayamayacağı | 4/10 | 9 |
| Bilerek bozulmuş veri | 2/10 | 9 |

Bu yüzden ajan ekibi bir denemedir, cevaplarına güvenme. Harita onu kullanmaz: haritadaki sayılar ayrı hesaplanır ve denetlenir.

## Ne nerede

| Klasör | İçinde ne var |
|---|---|
| `docs/` | Üretilmiş site |
| `harita/` | Sitenin kaynağı: kalıp, stil, JavaScript, iki dilde bütün metin |
| `kod/indir/` | Ham veriyi indirir, her dosyanın yanına künye yazar |
| `kod/birlestir/` | Açlık bölgeleriyle su noktalarını birleştirir, siteyi üretir |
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
| Soru cevaplayan ajan ekibi (LangGraph, Ollama ile yerel modeller) | Deneysel: çalışıyor ama sınavda 40 sorudan 10'unu bildi, yalnız Windows'ta denendi. [Nasıl çalışır](#veriye-soru-sor-ajan-ekibi) |
| Aylık otomatik güncelleme | Başlanmadı |

Sıradaki işler: [ROADMAP.md](ROADMAP.md) (İngilizce).

## Katkı

Düzeltme, çeviri, kod ve yeni fikir göndermekte ya da bunun üstüne kendi sürümünü kurmakta serbestsin. Yolu [CONTRIBUTING.md](CONTRIBUTING.md) anlatıyor (İngilizce). Issue ve PR'ı Türkçe de yazabilirsin. Bu yerlerden birini tanıyorsan ve haritada yanlış bir şey görüyorsan [bildirmen](../../issues/new/choose) çok işe yarar.

## Kaynaklar ve izinler

- **Kod:** [MIT](LICENSE).
- **Kendi yazdığımız belge ve harita metinleri:** [CC BY-NC 4.0](LICENSE-CONTENT.md). Kaynak gösterilir, ticari kullanılmaz.
- **Veri** bu iki iznin dışındadır, her kaynak kendi izniyle gelir:
  - Açlık düzeyi ve bölge sınırları: [FEWS NET](https://fews.net/).
  - Su noktaları: [WPdx](https://www.waterpointdata.org/). CC BY-SA 4.0 gibi davranılır, türevi aynı izinle paylaşılır.
  - [IPC](https://www.ipcinfo.org/) analizleri, sayfada değil, yalnız isteğe bağlı veritabanında: yalnız ticari olmayan kullanım, [CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/).
  - Kuraklık: değiştirilmiş Copernicus bilgisi içerir. Avrupa Komisyonu ile ECMWF bu kullanımdan sorumlu değildir.

Tam liste: [kaynaklar](KAYNAKLAR.md), [izinler](belgeler/1-izinler.txt), [nasıl kaynak gösterilir](belgeler/2-kaynak-gosterimi.txt). Bu kurumların hiçbiri projeyi onaylamış ya da desteklemiş değildir.
