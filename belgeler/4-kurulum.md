# 4. Kurulum

Kör Nokta Haritası. Son bakış: 31 Aralık 2026.

İki ayrı parça var ve biri ötekini gerektirmez:

- **Harita:** ham dosyalardan doğrudan üretilir. Veritabanı gerekmez. Çoğu kişiye bu yeter (adım 1-5).
- **Veritabanı:** tabloları SQL ile sorgulamak içindir, isteğe bağlı (adım 6).

**Denenmiş olan:** komutlar geliştirme bilgisayarında, Windows 11 üstünde yazıldı. Temiz bir bilgisayarda baştan sona denenmedi. macOS ve Linux'ta hiç denenmedi.

## 1. Gerekenler

| Ne | Sürüm | Ne için |
|---|---|---|
| Git | | Depoyu almak |
| Python | 3.12 ya da üstü. 3.14.6 ile denendi. 3.11 olmaz: numpy 2.5.0 kurulmaz, `kod/birlestir/sayfa.py` çalışmaz | Her şey |
| Boş disk | Yaklaşık 1 GB | Üç kaynağın ham dosyaları |
| Node.js | 24.18.0 ile denendi | İsteğe bağlı, yalnız bir test |
| Docker Desktop | Docker 29.8.2 ve Compose 5.5.1 ile denendi | Yalnız veritabanı |

## 2. Depoyu al, sanal ortam kur

```
git clone https://github.com/FlyerFukas/blind-spot-map.git
cd blind-spot-map
```

Önce Python'un sürümüne bak. Bilgisayarda birden çok Python olabilir ve `python` yazınca eskisi açılabilir. Windows'ta kurulu olanları `py` gösterir:

```
py -0p
```

Listeden 3.12 ya da üstü birini seç ve ortamı onunla kur. Örnek 3.14 için:

```
py -3.14 --version
py -3.14 -m venv .venv
```

`py` komutu yoksa yerine seçtiğin `python.exe` dosyasının tam yolunu yaz. macOS ve Linux'ta aynı iş `python3 --version` ve `python3 -m venv .venv` ile yapılır.

Ortamı etkinleştirmek gerekmez. Bundan sonraki komutlar ortamın kendi Python'unu yoluyla çağırır ve hepsi deponun kök klasöründe çalıştırılır. Komutlar PowerShell'e göre yazıldı, başka yerde yalnız baştaki yol değişir:

| Nerede | Baştaki yol |
|---|---|
| PowerShell, Komut İstemi | `.venv\Scripts\python.exe` |
| Git Bash | `.venv/Scripts/python.exe` |
| macOS, Linux | `.venv/bin/python` |

Doğru Python'un geldiğini gör, 3.12 ya da üstü yazmalı:

```
.venv\Scripts\python.exe --version
```

`.venv` klasörü `.gitignore` içindedir, depoya girmez.

## 3. Paketleri kur

Kodun kullandığı paketler kökteki `requirements.txt` içinde, sürümler geliştirme bilgisayarında kurulu olanlardır. Veritabanının ve testlerin paketleri de bu listededir:

```
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 4. Veriyi indir

Ham veri depoda yoktur, herkes kaynağından kendisi indirir. Harita için üç kaynak yeter:

```
.venv\Scripts\python.exe -X utf8 kod/indir/indir.py wpdx fews_aclik ghs_pop
.venv\Scripts\python.exe -X utf8 kod/temizle/nufus.py
```

İkinci komut nüfusu bölgelere toplar ve `veri/acik/temiz/nufus/` altına yazar. Ülke başına birkaç dakika sürebilir ve internet ister: sınırdaki hücreler için GHS-POP'un 100 m ızgarasından yalnız gereken parçaları okur. Atlanırsa haritayı ve veritabanını kuran betikler aynı işi kendileri yapar. Tablo hazırsa yeniden hesaplanmaz.

- Dosyalar `veri/acik/ham/wpdx/` ve `veri/fews/ham/` altına, nüfus ızgarası (tek dosya, 284 MB) `veri/acik/ham/ghs_pop/` altına iner. Her dosyanın yanına bir künye yazılır.
- Bir indirme başarısız olursa eski dosya yerinde kalır, komut sonunda hatayı yazar. Aynı komut yeniden çalıştırılabilir.
- Tek ülke için sonuna kodu eklenir: `.venv\Scripts\python.exe -X utf8 kod/indir/indir.py wpdx KEN`. Kodlar: `KEN`, `ETH`, `SOM`, `UGA`, `NGA`.
- Kaynak adı verilmezse iklim dışındaki bütün kaynaklar iner. Harita için gerekmez.

## 5. Haritayı üret ve aç

```
.venv\Scripts\python.exe -X utf8 kod/birlestir/uret.py izinli
.venv\Scripts\python.exe -X utf8 kod/birlestir/uret.py --ac
```

İlk komut siteyi `yayin/izinli/` altına yazar. İkincisi tarayıcıda açar: `http://localhost:8765/izinli/`, İngilizcesi `http://localhost:8765/izinli/en/`. Kapatmak için Ctrl+C.

- Yayımlanan sürümün adı `izinli`, yani yalnız yayın izni açık kaynaklarla kurulan sürüm. Açık depoda tek sürüm budur.
- `yayin/izinli/index.html` dosyasına çift tıklamak yetmez, sayfa bir sunucudan açılmalıdır.

**"SAYILAR TUTMUYOR" derse:** üretim, bölge sayılarını 30 Aralık 2026'da ölçülenlerle karşılaştırır ve fark varsa durur. Kaynaklardan biri o günden sonra yenilendiyse bu beklenen bir durumdur. Farkın nedenini bul, sonra `kod/birlestir/kaynaklar.py` içindeki `BEKLENEN` değerlerini değiştir. Kayıtların yaşı aynı dosyadaki `OLCU_GUNU` tarihine göre hesaplanır.

### Testler

```
.venv\Scripts\python.exe -X utf8 -m pytest test/test_indir.py -q
```

İndiricileri sahte veriyle sınar, internete çıkmaz.

```
.venv\Scripts\python.exe -X utf8 -m pytest test/test_nufus.py -q
```

Nüfusun toplanmasını küçük bir örnek ızgarayla sınar, internete çıkmaz.

```
.venv\Scripts\python.exe -X utf8 -m pytest test/test_yayin.py -q
```

Üretilen siteyi sınar. `yayin/izinli/` yoksa depodaki `docs/` klasörüne bakar, yani ham veri gerekmez. Ham veri ya da depoda olmayan ikinci sürümü isteyen testler atlanır, bu hata değildir.

## 6. Veritabanı (isteğe bağlı)

Veritabanı PostgreSQL 17 ve PostGIS 3.5'tir, Docker içinde çalışır (`kod/veritabani/compose.yml`).

**Bu depoyla kurulan veritabanı eksiktir.** Depoda olmayan iki şeyin yeri boş kalır, kurulum bunlar olmadan da biter:

- İklim tabloları ve ilçe sınırları (`CGAZ_ADM2.gpkg`), ayrı bir projeden gelir. Kuraklık sütunları boş, hali `yok` olur.
- Bazı kurumların su kayıtları, izin verilmediği ya da izin beklendiği için. Su için yalnız WPdx ve Nijerya'da GRID3 bulunur, `su_fiyati` görünümü boştur.

Önce açık kaynaklar indirilir:

```
.venv\Scripts\python.exe -X utf8 kod/indir/indir.py wpdx fews_aclik fews_fiyat wfp ipc ocha grid3 ghs_pop
```

Önce küçük bir dilim kurulur. Bu, `kornokta_deneme` adlı ayrı bir veritabanı açar:

```
.venv\Scripts\python.exe -X utf8 kod/veritabani/kur.py --ulke KEN --il Turkana
```

Sonra beş ülke, `kornokta` adıyla:

```
.venv\Scripts\python.exe -X utf8 kod/veritabani/kur.py
```

- Windows'ta Docker kapalıysa betik kendisi açar. Başka sistemlerde önce Docker'ı sen başlat.
- Elle parola girilmez. İlk çalışmada `kod/veritabani/.env` dosyasına iki parola üretilir. Bu dosya `.gitignore` içindedir, paylaşma.
- Bağlantı: `127.0.0.1`, port `5439`, kullanıcı `kornokta`. Parola `.env` içindeki `KORNOKTA_PAROLA`.
- Kurulum `<ad>_yeni` adlı ayrı bir veritabanında yapılır. Bir test kalırsa o silinir ve eskisi olduğu gibi çalışmaya devam eder.

Kurulumdan sonra denetlemek için (birkaç dakika sürer, beş ülkelik veritabanı kurulduktan sonra; yalnız dilim kuruluysa hata verir):

```
.venv\Scripts\python.exe -X utf8 -m pytest test/test_veritabani.py -q
```

Beklenen sayılar 30 Aralık 2026 verisinindir. Kaynaklardan biri yenilendiyse kurulum ya da test bu yüzden durabilir, bilinen kusurların sayısı `ayar/veritabani.toml` içindedir.

Görünümlerin sütunları [5-veri-sozlugu.md](5-veri-sozlugu.md) içinde. Bu veritabanına Türkçe soru sormak için ajan ekibi var, kurulumu `ajanlar/BENIOKU.txt` içinde.
