# 5. Veri sözlüğü

Son bakış: 31 Aralık 2026. Görünüm adları, sütunlar ve türler `kod/veritabani/SEMA.txt` ile karşılaştırıldı, 12 görünümün 204 sütunu da tutuyor. Açıklamalar `kod/veritabani/sql/2_gorunumler.sql` dosyasından. Açık depoyla kurulan veritabanında kuraklık, su fiyatı ve yayın izni olmayan kaynaklara özel sütunlar boş kalır ([4-kurulum.md](4-kurulum.md), adım 6).

Bu belge veritabanındaki `hazir` şemasının görünümlerini anlatır. Haritadan indirilen tablonun (`blind-spot-regions.csv`) sütunları ayrıdır, açıklamaları o tablonun yanındaki `README.txt` içindedir.

## Okurken bilinmesi gerekenler

- **Boş, sıfır demek değildir.** Değer yoksa sütun boştur ve hal `yok` yazar.
- **Dört hal vardır:** `taze`, `eski`, `yok`, `çelişkili`. İlk üçü verinin yaşını anlatır. `çelişkili`, iki kaynağın ya da kurumun aynı yer için birbirini tutmayan şey yazdığı anlamına gelir.
- **Taze sınırları** (bizim önerimiz, resmi ölçü değil): su 3 yıl, fiyat 12 ay, kuraklık 4 ay. Açlıkta ülkenin en yeni gözlemi taze sayılır.
- **Yaşlar bugüne göre değil, ölçü gününe göredir:** 2026-12-30.
- `bolge_no` sütunu olan görünümler birbirine onunla bağlanır. `ilce_kuraklik`, `ipc_aclik` ve `su_fiyati` içinde bu sütun yoktur, adla birleştirmek güvenli değildir.
- `izin` sütununda `bekliyor` yazan satır yayımlanmaz.
- **Türler:** `text` metin, `integer` ve `bigint` tam sayı, `numeric` ondalıklı sayı, `boolean` doğru ya da yanlış, `date` tarih.

## Görünümler

### bolge_ozet

Bölge başına tek satır: açlık, su, fiyat ve kuraklık yan yana.

| Sütun | Tür | Açıklama |
|---|---|---|
| `bolge_no` | text | FEWS NET bölge numarası (fnid). Görünümler bununla birleşir |
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `ulke_kodu` | text | Ülkenin üç harfli kodu: KEN, ETH, SOM, UGA, NGA |
| `il` | text | İl ya da eyalet, FEWS NET'in yazışıyla (Turkana, Borno). Uganda'da dört büyük bölge: Central, Eastern, Northern, Western |
| `ilce` | text | İlçe, FEWS NET'in yazışıyla. Kaynakta yoksa boş |
| `ara_birim` | text | İl ile ilçe arasındaki idari birim. Yalnız Etiyopya'da ve bazı bölgelerde dolu |
| `yore` | text | Birden çok ilçeyi kapsayan yöre adı, örnek: Karamoja. Yalnız ayarda tanımlı yörelerde dolu, boş olması hata değil |
| `gecim_kusagi` | text | FEWS NET geçim kuşağının İngilizce adı. Kuşağa bölünmeyen ülkede boş |
| `bolge_adi` | text | Bölgenin okunur adı: ilçe, il (geçim kuşağı) |
| `aclik_duzeyi` | integer | Gözlenen açlık düzeyi, 1 ile 5 arası: 1 asgari, 2 sıkıntılı, 3 kriz, 4 acil durum, 5 kıtlık. Tahmin değil gözlem. Nedenini söylemez |
| `krizde` | boolean | Doğruysa düzey 3 ve üstü. Yalnız yardım hesaba katılarak verilmiş düzey krizde sayılmaz |
| `yardim_dahil` | boolean | Doğruysa düzey, dağıtılan yardım hesaba katılarak verilmiş. Yardımsız düzeyi yayımlanmamış |
| `gozlem_ayi` | date | Açlık düzeyinin gözlendiği ay (ayın ilk günü yazar) |
| `aclik_hali` | text | Açlık verisinin hali. Ülkenin en yeni gözlemi taze sayılır |
| `tahmin_duzeyi` | integer | Bugünü kapsayan tahmin düzeyi. Gözlem değildir, gözlemle karıştırılmaz. Tahmin yoksa boş |
| `tahmin_baslangic` | date | Tahmin döneminin ilk günü |
| `tahmin_bitis` | date | Tahmin döneminin son günü |
| `su_hali` | text | Su noktası kaydının hali: taze, eski, yok ya da çelişkili. Suyun olup olmadığını değil kaydın yaşını anlatır |
| `su_yasi` | text | En yeni su kaydının yaşı, bütün kaynaklar birlikte: 0-3 yıl, 3-5 yıl, 5+ yıl, tarihsiz, yok. Sınırlar 3 ve 5 yıl |
| `su_son_tarih` | date | Bölgedeki en yeni su noktası kaydının tarihi, bütün kaynaklar birlikte |
| `su_nokta_sayisi` | integer | Bölgedeki ayrı su noktası sayısı, iki kaynakta da olan bir kez sayılır. Kayıt yoksa boş, bu orada su yok demek değildir |
| `su_kurum_sayisi` | integer | Bölgedeki su kayıtlarını bildiren ayrı kurum sayısı. Kurum adı yazmayan kaynak sayılmaz |
| `su_yasi_toplu_haric` | text | Yayın izni olmayan bir kaynağa özel, açıklaması burada verilmez |
| `su_yasi_izni_acik` | text | su_yasi ile aynı, yalnız yayın izni açık kaynaklarla |
| `su_son_tarih_izni_acik` | date | Yayın izni açık kaynaklardaki en yeni su kaydının tarihi |
| `su_izin` | text | Su kaynaklarından biri bile izin bekliyorsa bekliyor. Kayıt yoksa boş |
| `sinir_notu` | text | Yayın izni olmayan bir kaynağa özel, açıklaması burada verilmez |
| `fiyat_hali` | text | Temel tahıl fiyatının hali. 12 aydan eskiyse eski, 36 aydan eskiyse yok |
| `fiyat_urunu` | text | Fiyatı yazılan temel tahıl: beyaz mısır, kırmızı sorgum ya da sorgum |
| `fiyat_kg` | numeric | Bir kilogramın perakende fiyatı, ülkenin parasıyla. Yoksa boş, sıfır değil |
| `fiyat_para` | text | Fiyatın para birimi (KES, ETB, SOS, UGX, NGN) |
| `fiyat_ayi` | date | Fiyatın ait olduğu ay (ayın ilk günü yazar) |
| `fiyat_yasi_ay` | integer | Fiyat kaç aylık, ölçü gününe göre |
| `fiyat_yillik_degisim` | numeric | Aynı pazarda geçen yılın aynı ayına göre değişim, yüzde. Geçen yılın fiyatı yoksa boş |
| `fiyat_pazari` | text | Fiyatın alındığı pazar. Bölgenin içinde olmayabilir |
| `fiyat_pazar_km` | numeric | Pazarın bölgenin ortasına uzaklığı, kilometre. 100 km'den uzak pazar kullanılmaz |
| `fiyat_kaynagi` | text | Fiyatın kaynağı: WFP ya da FEWS NET |
| `fiyat_kurumu` | text | Fiyatı derleyen kurum |
| `fiyat_izin` | text | Fiyatın yayın izni: açık ya da bekliyor. Fiyat yoksa boş |
| `fiyat_son_bilinen_ay` | date | Yalnız fiyat çok eski olduğu için yok sayıldıysa dolu: son fiyatın ayı. Fiyatın kendisi yazılmaz |
| `fiyat_notu` | text | Fiyatın nereden geldiği ya da neden olmadığı, okunur cümle. Uzaklık sınırının zayıf olduğu ülkede bunu da yazar |
| `kuraklik_hali` | text | Kuraklık değerinin hali. 4 aydan eskiyse eski |
| `kuraklik_ayi` | date | Kuraklık değerinin ayı (ayın ilk günü yazar), değer bu ayla biten dönemi anlatır |
| `spei3` | numeric | Üç aylık kuraklık değeri (SPEI-3), yazan ayla biten üç ay. Eksi kurak, artı yağışlı. Yağışın ortalamanın yüzde kaçı olduğunu söylemez |
| `spei12` | numeric | On iki aylık kuraklık değeri (SPEI-12), yazan ayla biten on iki ay. Eksi kurak, artı yağışlı |
| `nufus` | bigint | Bölgede yaşayan kişi sayısı, tahmin: GHS-POP R2023A (Avrupa Komisyonu JRC) ızgarasının bölge sınırına göre toplamı. Tam sayı yazar ama kişi kişi doğru değildir, sayfada yuvarlanır. Aç ya da susuz kişi sayısı değildir. Boşsa bilinmiyor, 0 ise tahminde yaşayan görünmüyor |
| `nufus_yili` | integer | Nüfus tahmininin yılı (2025). Gözlem değil projeksiyondur |
| `nufus_guvensiz` | boolean | Doğruysa bölge 25 kilometrekareden küçük, çoğu kasaba: **nüfus tahmini güvenilir değildir**. 2.589 bölgenin 241'inde doğru |

### veri_durumu

Bölge ve konu başına tek satır, her bölgede dört satır: açlık, su, fiyat, kuraklık. Verinin taze, eski, yok ya da çelişkili olduğunu ve nedenini söyler.

| Sütun | Tür | Açıklama |
|---|---|---|
| `bolge_no` | text | FEWS NET bölge numarası (fnid). Görünümler bununla birleşir |
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `il` | text | İl ya da eyalet, FEWS NET'in yazışıyla (Turkana, Borno). Uganda'da dört büyük bölge: Central, Eastern, Northern, Western |
| `bolge_adi` | text | Bölgenin okunur adı: ilçe, il (geçim kuşağı) |
| `konu` | text | Verinin konusu: açlık, su, fiyat ya da kuraklık |
| `hal` | text | Verinin hali: taze, eski, yok ya da çelişkili. "yok" sıfır demek değildir, veri yok demektir |
| `neden` | text | Bu halin nedeni, okunur cümle |
| `tarih` | date | Verinin tarihi. Açlıkta gözlem ayı, suda en yeni kayıt, fiyatta ve kuraklıkta ay. Hal yok ise boş |
| `son_bilinen_tarih` | date | Yalnız değer çok eski olduğu için yok sayıldıysa dolu: o eski değerin tarihi |
| `kurum_sayisi` | integer | Veriyi bildiren ayrı kurum sayısı. Bilinmiyorsa boş |
| `izin` | text | Kaynağın yayın izni: açık ya da bekliyor. Bekliyor olan değer yayımlanamaz |

### su_kaydi

Bölge ve su kaynağı başına tek satır. Kaydı olmayan kaynak da satır olarak durur, su_yasi yok yazar ve sayılar boştur. Bir ilin sayısı satırlar toplanarak bulunur.

| Sütun | Tür | Açıklama |
|---|---|---|
| `bolge_no` | text | FEWS NET bölge numarası (fnid). Görünümler bununla birleşir |
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `il` | text | İl ya da eyalet, FEWS NET'in yazışıyla (Turkana, Borno). Uganda'da dört büyük bölge: Central, Eastern, Northern, Western |
| `ilce` | text | İlçe, FEWS NET'in yazışıyla. Kaynakta yoksa boş |
| `yore` | text | Birden çok ilçeyi kapsayan yöre adı, örnek: Karamoja. Yalnız ayarda tanımlı yörelerde dolu, boş olması hata değil |
| `bolge_adi` | text | Bölgenin okunur adı: ilçe, il (geçim kuşağı) |
| `kaynak` | text | Su kaynağının adı, örnek: WPdx, GRID3 |
| `su_yasi` | text | Bu kaynaktaki en yeni kaydın yaşı: 0-3 yıl, 3-5 yıl, 5+ yıl, tarihsiz, yok |
| `kayit_sayisi` | integer | Kayıt sayısı. Kayıt yoksa boş, bu orada su yok demek değildir |
| `nokta_sayisi` | integer | Ayrı su noktası sayısı |
| `en_eski_tarih` | date | En eski kaydın tarihi |
| `en_yeni_tarih` | date | En yeni kaydın tarihi. Gelecek tarihli kayıt sayılmaz |
| `en_yeni_tarih_toplu_haric` | date | Yayın izni olmayan bir kaynağa özel, açıklaması burada verilmez |
| `tarihsiz_kayit` | integer | Tarihi bilinmeyen kayıt sayısı |
| `toplu_kayit` | integer | Yayın izni olmayan bir kaynağa özel, açıklaması burada verilmez |
| `ortak_nokta` | integer | Başka bir kaynakta da 100 metre içinde olan nokta sayısı. İki kaynak toplanırken bu kadarı çıkarılır |
| `su_var_yazan` | integer | Kaynağın "su var" yazdığı nokta sayısı, noktanın son kaydına göre. Kaynak durumu hiç yazmıyorsa boş |
| `su_yok_yazan` | integer | Kaynağın "su yok" yazdığı nokta sayısı. Sıfır, böyle yazan nokta yok demektir. Kaynak durumu hiç yazmıyorsa boş |
| `durumu_bilinmeyen` | integer | Kaynağın durumunu bilinmiyor yazdığı nokta sayısı. Kaynak durumu hiç yazmıyorsa boş |
| `kurum_sayisi` | integer | Veriyi bildiren ayrı kurum sayısı. Bilinmiyorsa boş |
| `kurumlar` | text | Kaydı bildiren kurumların adları |
| `izin` | text | Kaynağın yayın izni: açık ya da bekliyor. Bekliyor olan değer yayımlanamaz |

### pazar_fiyati

Pazar, ürün ve ay başına fiyat, son 36 ay. Bir pazarın iki ayını kıyaslamak için. Serinin tamamı daha eskiyse tek satır kalır: fiyat boş, hal yok.

| Sütun | Tür | Açıklama |
|---|---|---|
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `il` | text | Pazarın içinde olduğu bölgenin ili. Pazar hiçbir bölgeye düşmüyorsa boş |
| `pazar` | text | Pazarın adı, kaynağın yazışıyla (Shashemene, Lodwar) |
| `pazar_no` | text | Pazarın kaynaktaki numarası |
| `bolge_no` | text | Pazarın içinde olduğu bölge. Hiçbir bölgeye düşmüyorsa boş |
| `kaynak` | text | Fiyatın kaynağı: WFP ya da FEWS NET. Aynı pazar iki kaynakta da olabilir, karıştırılmaz |
| `kurum` | text | Fiyatı derleyen kurum |
| `urun` | text | Ürünün kaynaktaki İngilizce adı, örnek: Maize (white), Maize Grain (White) |
| `urun_grubu` | text | Ürünün Türkçe ortak adı: beyaz mısır, kırmızı sorgum, sorgum. Öteki ürünlerde boş |
| `mense` | text | Ürünün menşei: yerel, ithal, yerel ya da ithal |
| `tur` | text | Fiyat türü: perakende ya da toptan. İkisi karıştırılmaz |
| `birim` | text | Fiyatın birimi: kg ya da litre |
| `satis_birimi` | text | Kaynakta fiyatın verildiği birim, örnek: 100 KG. fiyat sütunu bundan bir kilograma çevrilmiştir |
| `para` | text | Para birimi |
| `hal` | text | Satırdaki fiyatın hali: 12 aya kadar taze, sonra eski, 36 aydan eskiyse yok |
| `en_yeni` | boolean | Doğruysa bu satır o pazar ve ürünün en yeni fiyatı |
| `ay` | date | Fiyatın ayı (ayın ilk günü yazar). Hal yok ise boş |
| `fiyat` | numeric | Bir kilogramın ya da litrenin fiyatı. Yoksa boş, sıfır değil |
| `gecen_yil_fiyati` | numeric | Aynı pazar, ürün ve fiyat türünün geçen yıl aynı aydaki fiyatı. Kaynakta yoksa boş |
| `yillik_degisim` | numeric | Geçen yılın aynı ayına göre değişim, yüzde. Artı artış, eksi düşüş. Geçen yılın fiyatı yoksa boş |
| `son_fiyat_ayi` | date | O pazar ve ürünün en son fiyat ayı, fiyat yok sayılsa da yazar |
| `neden` | text | Fiyatın neden yok sayıldığı ya da neden kıyaslanamadığı. Pazar uzaklığı sınırının zayıf olduğu ülkede bunu da yazar |
| `izin` | text | Kaynağın yayın izni: açık ya da bekliyor. Bekliyor olan değer yayımlanamaz |

### kuraklik_aylik

FEWS NET bölgesi ve ay başına kuraklık, yağış ve sıcaklık. Değer iklim ilçelerinden alan payıyla aktarılmıştır.

| Sütun | Tür | Açıklama |
|---|---|---|
| `bolge_no` | text | FEWS NET bölge numarası (fnid). Görünümler bununla birleşir |
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `il` | text | İl ya da eyalet, FEWS NET'in yazışıyla (Turkana, Borno). Uganda'da dört büyük bölge: Central, Eastern, Northern, Western |
| `ilce` | text | İlçe, FEWS NET'in yazışıyla. Kaynakta yoksa boş |
| `yore` | text | Birden çok ilçeyi kapsayan yöre adı, örnek: Karamoja. Yalnız ayarda tanımlı yörelerde dolu, boş olması hata değil |
| `bolge_adi` | text | Bölgenin okunur adı: ilçe, il (geçim kuşağı) |
| `ay` | date | Ay (ayın ilk günü yazar): 2026-09-01, Temmuz-Eylül 2026'nın SPEI-3 değerini taşır. Bölgenin değeri hiç yoksa boş |
| `hal` | text | Kuraklık değerinin hali: 4 aya kadar taze, sonra eski, değer yoksa yok |
| `spei3` | numeric | Üç aylık kuraklık değeri (SPEI-3), yazan ayla biten üç ay. Eksi kurak, artı yağışlı. Yağışın ortalamanın yüzde kaçı olduğunu söylemez |
| `spei12` | numeric | On iki aylık kuraklık değeri (SPEI-12), yazan ayla biten on iki ay. Eksi kurak, artı yağışlı |
| `yagis_mm` | numeric | O ayın yağışı, milimetre |
| `sicaklik_c` | numeric | O ayın ortalama sıcaklığı, santigrat derece |
| `iklim_ilcesi_sayisi` | integer | Değerin kaç iklim ilçesinden hesaplandığı |
| `alan_payi` | numeric | Alanın yüzde kaçının iklim ilçeleriyle örtüştüğü |
| `neden` | text | Bu halin nedeni, okunur cümle |

### ilce_kuraklik

Resmi ilçe (OCHA sınırı) ve ay başına kuraklık, yağış ve sıcaklık. İlçe sorusu buradan, bölge sorusu kuraklik_aylik'ten cevaplanır.

| Sütun | Tür | Açıklama |
|---|---|---|
| `ilce_kodu` | text | OCHA'nın ilçe kodu |
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `il` | text | İlçenin bağlı olduğu il, OCHA'nın yazışıyla. FEWS NET'in yazışından farklı olabilir |
| `ilce` | text | İlçenin adı, OCHA'nın yazışıyla |
| `yore` | text | Birden çok ilçeyi kapsayan yöre adı, örnek: Karamoja. Yalnız ayarda tanımlı yörelerde dolu, boş olması hata değil |
| `ay` | date | Ay (ayın ilk günü yazar): 2026-09-01, Temmuz-Eylül 2026'nın SPEI-3 değerini taşır. İlçenin değeri hiç yoksa boş |
| `hal` | text | Kuraklık değerinin hali: 4 aya kadar taze, sonra eski, değer yoksa yok |
| `spei3` | numeric | Üç aylık kuraklık değeri (SPEI-3), yazan ayla biten üç ay. Eksi kurak, artı yağışlı. Yağışın ortalamanın yüzde kaçı olduğunu söylemez |
| `spei12` | numeric | On iki aylık kuraklık değeri (SPEI-12), yazan ayla biten on iki ay. Eksi kurak, artı yağışlı |
| `yagis_mm` | numeric | O ayın yağışı, milimetre |
| `sicaklik_c` | numeric | O ayın ortalama sıcaklığı, santigrat derece |
| `iklim_ilcesi_sayisi` | integer | Değerin kaç iklim ilçesinden hesaplandığı |
| `alan_payi` | numeric | Alanın yüzde kaçının iklim ilçeleriyle örtüştüğü |
| `neden` | text | Bu halin nedeni, okunur cümle |

### ipc_aclik

IPC açlık analizi, ayrı kaynak. FEWS NET'in düzeyleriyle birleştirilmez. Burada olmayan alan incelenmemiştir, sorun yok demek değildir. Kullanılmayan ülkede tek satır vardır, hal yok yazar.

| Sütun | Tür | Açıklama |
|---|---|---|
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `ust_alan` | text | Alanın bağlı olduğu üst alan. Kaynakta yoksa boş |
| `alan` | text | IPC'nin incelediği alanın adı |
| `analiz_ayi` | date | Analizin yapıldığı ay |
| `donem` | text | Dönem: şimdiki, birinci tahmin ya da ikinci tahmin. Yalnız şimdiki gözlemdir |
| `baslangic` | date | Dönemin ilk günü |
| `bitis` | date | Dönemin son günü |
| `hal` | text | Dönem bitmediyse taze, bittiyse eski, ülkede veri yoksa yok |
| `kisi_sayisi` | bigint | İncelenen kişi sayısı |
| `duzey1_kisi` | bigint | 1. düzeydeki kişi sayısı. Kaynakta yazmıyorsa boş |
| `duzey2_kisi` | bigint | 2. düzeydeki kişi sayısı. Kaynakta yazmıyorsa boş |
| `duzey3_kisi` | bigint | 3. düzeydeki (kriz) kişi sayısı. Kaynakta yazmıyorsa boş |
| `duzey4_kisi` | bigint | 4. düzeydeki (acil durum) kişi sayısı. Kaynakta yazmıyorsa boş |
| `duzey5_kisi` | bigint | 5. düzeydeki (felaket) kişi sayısı. Kaynakta yazmıyorsa boş |
| `duzey3_ustu_kisi` | bigint | 3, 4 ve 5. düzeydeki kişilerin toplamı. Ötekilerle bir daha toplanmaz |
| `duzey3_ustu_yuzde` | numeric | 3. düzey ve üstündeki kişilerin yüzdesi |
| `neden` | text | Dönemin gözlem mi tahmin mi olduğu ya da verinin neden olmadığı. Açlığın nedenini söylemez |
| `izin` | text | Kaynağın yayın izni: açık ya da bekliyor. Bekliyor olan değer yayımlanamaz |

### kaynak_durumu

Ülke ve kaynak başına tek satır: ülkenin tamamında kaç kayıt var, en yenisi ne zaman, kaynak kullanılıyor mu. "Kayıtlar nerede bitiyor" sorusu buradan cevaplanır.

| Sütun | Tür | Açıklama |
|---|---|---|
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `ulke_kodu` | text | Ülkenin üç harfli kodu: KEN, ETH, SOM, UGA, NGA |
| `konu` | text | Verinin konusu: açlık, su, fiyat, su fiyatı ya da kuraklık. Çatışma ve neden verisi yoktur |
| `kaynak` | text | Verinin kaynağı |
| `hal` | text | Ülkedeki en yeni kaydın hali: taze, eski ya da yok. Taze olması her bölgede taze kayıt olduğu anlamına gelmez, bölge için veri_durumu görünümüne bakılır |
| `kayit_sayisi` | integer | Ülkedeki kayıt sayısı, bölgeye düşmeyenler dahil. Kaynak yoksa boş |
| `en_eski_tarih` | date | En eski kaydın tarihi |
| `en_yeni_tarih` | date | En yeni kaydın tarihi. Gelecek tarihli kayıt sayılmaz |
| `tarihsiz_kayit` | integer | Tarihi bilinmeyen su kaydı sayısı. Yoksa ya da konu su değilse boş |
| `bolgeye_dusmeyen_kayit` | integer | Yeri hiçbir FEWS NET bölgesine düşmeyen su kaydı sayısı. Yoksa ya da konu su değilse boş |
| `su_durumu_yazan_kayit` | integer | Suyun var ya da yok olduğunu yazan kayıt sayısı. Sıfırsa kaynak durumu hiç yazmıyor. Konu su değilse boş |
| `indirme_gunu` | date | Dosyanın indirildiği gün |
| `olcu_gunu` | date | Bütün yaşların hesaplandığı gün. Bugün denince bu gün anlaşılır |
| `neden` | text | Kaynağın neden kullanılmadığı ya da neyi söylemediği |
| `izin` | text | Kaynağın yayın izni: açık ya da bekliyor. Bekliyor olan değer yayımlanamaz |

### aktarma

Değerin bölgeye nasıl taşındığı: doğrudan, en yakın pazardan ya da alan payıyla. Değeri yok olan fiyat ve kuraklık için satır yoktur.

| Sütun | Tür | Açıklama |
|---|---|---|
| `bolge_no` | text | FEWS NET bölge numarası (fnid). Görünümler bununla birleşir |
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `il` | text | İl ya da eyalet, FEWS NET'in yazışıyla (Turkana, Borno). Uganda'da dört büyük bölge: Central, Eastern, Northern, Western |
| `bolge_adi` | text | Bölgenin okunur adı: ilçe, il (geçim kuşağı) |
| `konu` | text | Verinin konusu: açlık, su, fiyat ya da kuraklık |
| `yontem` | text | Taşıma yöntemi, okunur cümle |
| `uzaklik_km` | integer | Fiyatta pazarın bölgeye uzaklığı, kilometre. Öteki konularda boş |
| `alan_payi` | integer | Kuraklıkta bölgenin yüzde kaçının iklim ilçeleriyle örtüştüğü. Öteki konularda boş |
| `uyari` | text | Fiyat aktarımının gerekçesi bu ülkede zayıfsa nedeni. Değilse boş |

### veri_uyarisi

Kaynak verideki kusurlar: temizlikte elenen, düzeltilen, işaretlenen ya da testin yakaladığı satırlar, yer, kaynak ve tür başına sayılmış. Hiç satır olmaması verinin kusursuz olduğunu kanıtlamaz. Kurallar `kod/veritabani/sql/1b_uyarilar.sql`, "bilinen" sayılanlar `ayar/veritabani.toml` içindedir.

| Sütun | Tür | Açıklama |
|---|---|---|
| `ulke` | text | Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya |
| `ulke_kodu` | text | Ülkenin üç harfli kodu: KEN, ETH, SOM, UGA, NGA |
| `il` | text | Kusurun olduğu il. Boşsa yeri bilinmiyor ya da ülkenin geneline ait, il sorusunda bu satırlara da bakılır |
| `bolge_no` | text | Yalnız tek bir bölge etkilenmişse dolu. Boşsa il düzeyindeki satıra bakılır |
| `konu` | text | Kusurun konusu: açlık, su, kuraklık, fiyat ya da sınır. Kuyu başı su fiyatı fiyat konusundadır |
| `kaynak` | text | Kusurun olduğu kaynak |
| `donem` | date | Etkilenen en yeni gün ya da ay. Kusurun dönemi yoksa boş |
| `uyari_turu` | text | Kusurun türü, örnek: gelecek tarih, toplu tarih, fiyat sıçraması. `bilinen` yazıyorsa incelenmiş ve olağan ya da görünümlerdeki değerlerden eski dönemin kusurudur, türü açıklamada yazar |
| `aciklama` | text | Hangi değerin neden kuşkulu olduğu, ne kadar satırı etkilediği ve ne yapıldığı, okunur tek cümle |
| `satir_sayisi` | integer | Etkilenen satır sayısı |

### sozluk

Bütün görünümlerin ve sütunların açıklaması. Bir sütunun ne demek olduğu buradan okunur.

| Sütun | Tür | Açıklama |
|---|---|---|
| `gorunum` | text | Görünümün adı |
| `sutun` | text | Sütunun adı. Boşsa satır görünümün kendisini anlatır |
| `sira` | integer | Sütunun görünümdeki sırası. 0 görünümün kendisidir |
| `tur` | text | Sütunun veri türü |
| `aciklama` | text | Türkçe açıklama |

### su_fiyati

Bu görünümün tamamı yayın izni olmayan bir kaynağa dayanır. Yalnız sütun adları ve türleri yazılır:

`ulke` (text), `il` (text), `hal` (text), `ceyrek` (date), `ceyrek_adi` (text), `kuyu_sayisi` (integer), `fiyat_dolar_200l` (numeric), `kiyaslanan_kuyu` (integer), `artan_kuyu` (integer), `azalan_kuyu` (integer), `ceyreklik_degisim` (numeric), `yillik_degisim` (numeric), `neden` (text), `izin` (text).
