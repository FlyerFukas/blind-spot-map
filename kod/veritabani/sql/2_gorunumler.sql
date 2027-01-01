-- Ajanın gördüğü tek katman: hazir şemasındaki 12 görünüm. Hesap burada yapılmaz, 1_tablolar.sql ve 1b_uyarilar.sql'de bir kez yapılmıştır.
-- Türler sade (metin, sayı, tarih). Değer yoksa boştur ve hal "yok" yazar, hiçbir yerde sıfır yazılmaz. Ülke adıyla yazılır (Kenya).
-- Görünümde kendi işlevimiz kullanılmaz: ajanın temiz ve hazir_tablo'da hiçbir yetkisi yok, işlevi çağıramaz.

CREATE VIEW hazir.bolge_ozet AS
SELECT b.bolge_no, u.ad ulke, u.kod ulke_kodu, b.il, b.ilce, b.ara_birim, y.yore, b.gecim_kusagi, b.bolge_adi,
  o.aclik_duzeyi::int aclik_duzeyi, o.aclik_duzeyi >= a.kriz_duzey AND NOT o.yardim_dahil krizde, o.yardim_dahil, o.aclik_tarihi gozlem_ayi, va.hal::text aclik_hali, o.tahmin_duzeyi::int tahmin_duzeyi, o.tahmin_bas tahmin_baslangic, o.tahmin_bit tahmin_bitis,
  vs.hal::text su_hali, o.su_yasi::text su_yasi, o.su_son su_son_tarih, o.su_nokta::int su_nokta_sayisi, o.su_kurum::int su_kurum_sayisi, o.su_yasi_toplusuz::text su_yasi_toplu_haric, o.su_yasi_acik::text su_yasi_izni_acik, o.su_son_acik su_son_tarih_izni_acik, o.su_izin::text su_izin, o.sinir_notu,
  vf.hal::text fiyat_hali, o.fiyat_urun fiyat_urunu, round(o.fiyat::numeric, 2) fiyat_kg, o.fiyat_para, o.fiyat_ay fiyat_ayi, f.yas_ay fiyat_yasi_ay, o.fiyat_degisim fiyat_yillik_degisim, o.pazar fiyat_pazari, round(o.pazar_km::numeric, 1) fiyat_pazar_km, o.fiyat_kaynagi, o.fiyat_kurumu, o.fiyat_izin::text fiyat_izin,
  f.son_ay fiyat_son_bilinen_ay, vf.neden fiyat_notu, vk.hal::text kuraklik_hali, CASE WHEN o.spei3 IS NOT NULL THEN o.iklim_ay END kuraklik_ayi, round(o.spei3::numeric, 2) spei3, round(o.spei12::numeric, 2) spei12,
  o.nufus, o.nufus_yili, o.nufus_guvensiz
FROM hazir_tablo.bolge_ozet o JOIN temiz.bolge b USING (bolge_no) JOIN temiz.ulke u ON u.kod = b.ulke CROSS JOIN temiz.ayar a LEFT JOIN temiz.yore y ON (y.ulke, y.ilce) = (b.ulke, b.ilce) LEFT JOIN hazir_tablo.bolge_fiyat f USING (bolge_no)
LEFT JOIN hazir_tablo.veri_durumu va ON va.bolge_no = b.bolge_no AND va.konu = 'açlık' LEFT JOIN hazir_tablo.veri_durumu vs ON vs.bolge_no = b.bolge_no AND vs.konu = 'su'
LEFT JOIN hazir_tablo.veri_durumu vf ON vf.bolge_no = b.bolge_no AND vf.konu = 'fiyat' LEFT JOIN hazir_tablo.veri_durumu vk ON vk.bolge_no = b.bolge_no AND vk.konu = 'kuraklık';

CREATE VIEW hazir.veri_durumu AS
SELECT v.bolge_no, u.ad ulke, b.il, b.bolge_adi, v.konu::text konu, v.hal::text hal, v.neden, v.tarih, v.son_bilinen son_bilinen_tarih, v.kurum_sayisi, v.izin::text izin
FROM hazir_tablo.veri_durumu v JOIN temiz.bolge b USING (bolge_no) JOIN temiz.ulke u ON u.kod = b.ulke;

CREATE VIEW hazir.su_kaydi AS
SELECT s.bolge_no, u.ad ulke, b.il, b.ilce, y.yore, b.bolge_adi, s.kaynak, s.yas::text su_yasi, s.kayit::int kayit_sayisi, s.nokta::int nokta_sayisi, s.ilk en_eski_tarih, s.son en_yeni_tarih, s.son_toplusuz en_yeni_tarih_toplu_haric, s.tarihsiz::int tarihsiz_kayit, s.toplu::int toplu_kayit, s.ortak::int ortak_nokta,
  s.su_var::int su_var_yazan, s.su_yok::int su_yok_yazan, s.bilinmiyor::int durumu_bilinmeyen, s.kurum::int kurum_sayisi, s.kurumlar, coalesce(s.izin, (SELECT max(k.izin) FROM hazir_tablo.kaynak_durumu k WHERE k.ulke = s.ulke AND k.konu = 'su' AND k.kaynak = s.kaynak))::text izin
FROM hazir_tablo.su_kaydi s JOIN temiz.bolge b USING (bolge_no) JOIN temiz.ulke u ON u.kod = b.ulke LEFT JOIN temiz.yore y ON (y.ulke, y.ilce) = (b.ulke, b.ilce);

CREATE VIEW hazir.pazar_fiyati AS
SELECT u.ad ulke, b.il, p.pazar, p.pazar_no, p.bolge_no, p.kaynak, p.kurum, p.urun, p.grup urun_grubu, p.mense, p.tur::text tur, p.birim, p.satis_birimi, p.para, p.hal::text hal, p.en_yeni, p.ay, round(p.fiyat::numeric, 2) fiyat, round(p.gecen_yil::numeric, 2) gecen_yil_fiyati, p.degisim yillik_degisim, p.son_ay son_fiyat_ayi,
  CASE WHEN p.hal = 'yok' THEN format('Son fiyat %s ayından, %s aydan eski olduğu için yok sayıldı', to_char(p.son_ay, 'YYYY-MM'), a.fiyat_yok_ay) WHEN p.degisim IS NULL THEN 'Geçen yılın aynı ayı yok, kıyaslanamaz' ELSE 'Geçen yılın aynı ayıyla kıyaslandı' END || coalesce('. ' || u.pazar_notu, '') neden, p.izin::text izin
FROM hazir_tablo.pazar_fiyati p JOIN temiz.ulke u ON u.kod = p.ulke CROSS JOIN temiz.ayar a LEFT JOIN temiz.bolge b USING (bolge_no);

CREATE VIEW hazir.su_fiyati AS
SELECT u.ad ulke, s.il, s.hal::text hal, s.ceyrek, to_char(s.ceyrek, 'YYYY "Ç"Q') ceyrek_adi, s.kuyu::int kuyu_sayisi, round(s.fiyat::numeric, 3) fiyat_dolar_200l, s.kiyaslanan::int kiyaslanan_kuyu, s.artan::int artan_kuyu, s.azalan::int azalan_kuyu, round(s.degisim::numeric, 1) ceyreklik_degisim, round(s.yillik::numeric, 1) yillik_degisim, s.neden, s.izin::text izin
FROM hazir_tablo.su_fiyati s JOIN temiz.ulke u ON u.kod = s.ulke;

CREATE VIEW hazir.kuraklik_aylik AS
SELECT b.bolge_no, u.ad ulke, b.il, b.ilce, y.yore, b.bolge_adi, i.ay, CASE WHEN coalesce(i.spei3, i.spei12) IS NULL THEN 'yok' WHEN i.ay >= a.kuraklik THEN 'taze' ELSE 'eski' END hal, round(i.spei3::numeric, 2) spei3, round(i.spei12::numeric, 2) spei12, round(i.yagis_mm::numeric, 1) yagis_mm, round(i.sicaklik_c::numeric, 1) sicaklik_c, i.ilce_sayisi::int iklim_ilcesi_sayisi, round(least(100 * i.pay, 100)::numeric) alan_payi,
  CASE WHEN i.ay IS NULL THEN 'Bölgenin yarısından azı iklim ilçeleriyle örtüşüyor, değer yazılmadı' WHEN coalesce(i.spei3, i.spei12) IS NULL THEN 'Bu ay için kuraklık değeri inmedi, yalnız yağış ve sıcaklık var' ELSE 'Alan payıyla ortalama' END neden
FROM temiz.bolge b JOIN temiz.ulke u ON u.kod = b.ulke CROSS JOIN hazir_tablo.ay_siniri a LEFT JOIN temiz.yore y ON (y.ulke, y.ilce) = (b.ulke, b.ilce) LEFT JOIN temiz.iklim_hedef i ON i.tur = 'bölge' AND i.hedef = b.bolge_no;

CREATE VIEW hazir.ilce_kuraklik AS
SELECT d.kod ilce_kodu, u.ad ulke, d.il, d.ad ilce, y.yore, i.ay, CASE WHEN coalesce(i.spei3, i.spei12) IS NULL THEN 'yok' WHEN i.ay >= a.kuraklik THEN 'taze' ELSE 'eski' END hal, round(i.spei3::numeric, 2) spei3, round(i.spei12::numeric, 2) spei12, round(i.yagis_mm::numeric, 1) yagis_mm, round(i.sicaklik_c::numeric, 1) sicaklik_c, i.ilce_sayisi::int iklim_ilcesi_sayisi, round(least(100 * i.pay, 100)::numeric) alan_payi,
  CASE WHEN i.ay IS NULL THEN 'İlçenin yarısından azı iklim ilçeleriyle örtüşüyor, değer yazılmadı' WHEN coalesce(i.spei3, i.spei12) IS NULL THEN 'Bu ay için kuraklık değeri inmedi, yalnız yağış ve sıcaklık var' ELSE 'Alan payıyla ortalama' END neden
FROM temiz.ilce d JOIN temiz.ulke u ON u.kod = d.ulke CROSS JOIN hazir_tablo.ay_siniri a LEFT JOIN temiz.yore y ON (y.ulke, y.ilce) = (d.ulke, d.ad) LEFT JOIN temiz.iklim_hedef i ON i.tur = 'ilçe' AND i.hedef = d.kod;

CREATE VIEW hazir.ipc_aclik AS
SELECT u.ad ulke, i.ust_alan, i.alan, i.analiz analiz_ayi, i.donem, i.baslangic, i.bitis, CASE WHEN i.alan IS NULL THEN 'yok' WHEN a.olcu_gunu <= i.bitis THEN 'taze' ELSE 'eski' END hal, i.kisi kisi_sayisi, i.d1 duzey1_kisi, i.d2 duzey2_kisi, i.d3 duzey3_kisi, i.d4 duzey4_kisi, i.d5 duzey5_kisi, i.d3_ustu duzey3_ustu_kisi, round((100 * i.pay_d3_ustu)::numeric, 1) duzey3_ustu_yuzde,
  CASE WHEN i.alan IS NOT NULL THEN CASE WHEN i.donem = 'şimdiki' THEN 'Gözlem dönemi' ELSE 'Tahmin dönemi, gözlem değil' END ELSE coalesce('Kullanılmıyor: ' || (u.kullanma ->> 'ipc'), 'Bu ülke için kayıt gelmedi') END neden, coalesce(i.izin, 'bekliyor')::text izin
FROM temiz.ulke u CROSS JOIN temiz.ayar a LEFT JOIN temiz.ipc i ON i.ulke = u.kod;

CREATE VIEW hazir.kaynak_durumu AS
SELECT u.ad ulke, u.kod ulke_kodu, k.konu, k.kaynak, k.hal::text hal, k.kayit::int kayit_sayisi, k.ilk en_eski_tarih, k.son en_yeni_tarih, k.tarihsiz::int tarihsiz_kayit, k.disarida::int bolgeye_dusmeyen_kayit, k.durumu_yazan::int su_durumu_yazan_kayit, k.indirme indirme_gunu, a.olcu_gunu, k.neden, k.izin::text izin
FROM hazir_tablo.kaynak_durumu k JOIN temiz.ulke u ON u.kod = k.ulke CROSS JOIN temiz.ayar a;

CREATE VIEW hazir.aktarma AS
SELECT t.bolge_no, u.ad ulke, b.il, b.bolge_adi, t.konu::text konu, t.yontem, t.uzaklik_km::int uzaklik_km, t.ortusme::int alan_payi, CASE WHEN t.konu = 'fiyat' THEN u.pazar_notu END uyari
FROM hazir_tablo.aktarma t JOIN temiz.bolge b USING (bolge_no) JOIN temiz.ulke u ON u.kod = b.ulke;

CREATE VIEW hazir.veri_uyarisi AS
SELECT u.ad ulke, u.kod ulke_kodu, v.il, v.bolge_no, v.konu, v.kaynak, v.donem, CASE WHEN v.bilinen THEN 'bilinen' ELSE v.tur END uyari_turu, CASE WHEN v.bilinen THEN 'Bilinen kusur, ' || v.tur || ': ' ELSE '' END || v.metin aciklama, v.satir satir_sayisi
FROM hazir_tablo.veri_uyarisi v JOIN temiz.ulke u ON u.kod = v.ulke;

-- Açıklamalar aşağıdaki COMMENT'lerden okunur, ayrı bir liste tutulmaz.
CREATE VIEW hazir.sozluk AS
SELECT c.relname::text gorunum, a.attname::text sutun, coalesce(a.attnum, 0)::int sira, format_type(a.atttypid, a.atttypmod) tur, CASE WHEN a.attnum IS NULL THEN obj_description(c.oid, 'pg_class') ELSE col_description(c.oid, a.attnum) END aciklama
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace CROSS JOIN LATERAL (SELECT attname, attnum, atttypid, atttypmod FROM pg_attribute WHERE attrelid = c.oid AND attnum > 0 AND NOT attisdropped UNION ALL SELECT NULL, NULL, NULL, NULL) a
WHERE n.nspname = 'hazir' AND c.relkind = 'v';

-- ---- açıklamalar. '*' o adı taşıyan bütün sütunlara yazılır, görünüm adıyla yazılan onu ezer. Boş sütun adı görünümün kendisidir. {ad} ayardaki sayıdır. ----
CREATE TEMP TABLE acik (gorunum text, sutun text, metin text, PRIMARY KEY (gorunum, sutun)) ON COMMIT DROP;
INSERT INTO acik VALUES
('*', 'bolge_no', 'FEWS NET bölge numarası (fnid). Görünümler bununla birleşir'),
('*', 'ulke', 'Ülkenin Türkçe adı: Kenya, Etiyopya, Somali, Uganda, Nijerya'),
('*', 'ulke_kodu', 'Ülkenin üç harfli kodu: KEN, ETH, SOM, UGA, NGA'),
('*', 'il', 'İl ya da eyalet, FEWS NET''in yazışıyla (Turkana, Borno, Bakool). Uganda''da dört büyük bölge: Central, Eastern, Northern, Western'),
('*', 'ilce', 'İlçe, FEWS NET''in yazışıyla. Kaynakta yoksa boş'),
('*', 'yore', 'Birden çok ilçeyi kapsayan yöre adı, örnek: Karamoja. Yalnız ayarda tanımlı yörelerde dolu, boş olması hata değil'),
('*', 'bolge_adi', 'Bölgenin okunur adı: ilçe, varsa ara birim, il (geçim kuşağı)'),
('*', 'hal', 'Verinin hali: taze, eski, yok ya da çelişkili. "yok" sıfır demek değildir, veri yok demektir'),
('*', 'neden', 'Bu halin nedeni, okunur cümle. Cevapta aynen kullanılabilir'),
('*', 'izin', 'Kaynağın yayın izni: açık ya da bekliyor. Bekliyor olan değer yayımlanamaz'),
('*', 'konu', 'Verinin konusu: açlık, su, fiyat ya da kuraklık'),
('*', 'kaynak', 'Verinin kaynağı'),
('*', 'spei3', 'Üç aylık kuraklık değeri (SPEI-3), yazan ayla biten üç ay. Eksi kurak, artı yağışlı. Yağışın ortalamanın yüzde kaçı olduğunu söylemez'),
('*', 'spei12', 'On iki aylık kuraklık değeri (SPEI-12), yazan ayla biten on iki ay. Eksi kurak, artı yağışlı'),
('*', 'yagis_mm', 'O ayın yağışı, milimetre'),
('*', 'sicaklik_c', 'O ayın ortalama sıcaklığı, santigrat derece'),
('*', 'iklim_ilcesi_sayisi', 'Değerin kaç iklim ilçesinden hesaplandığı'),
('*', 'alan_payi', 'Alanın yüzde kaçının iklim ilçeleriyle örtüştüğü'),
('*', 'kurum_sayisi', 'Veriyi bildiren ayrı kurum sayısı. Bilinmiyorsa boş'),
('*', 'en_eski_tarih', 'En eski kaydın tarihi'),
('*', 'en_yeni_tarih', 'En yeni kaydın tarihi. Gelecek tarihli ve toplu aktarım günlü kayıt sayılmaz'),
('*', 'tarihsiz_kayit', 'Tarihi bilinmeyen kayıt sayısı (boş, gelecek tarihli ya da toplu aktarım günü)'),

('bolge_ozet', '', 'Bölge başına tek satır: açlık, su, fiyat ve kuraklık yan yana. Kaç bölge sorusu buradan sayılır'),
('bolge_ozet', 'ara_birim', 'İl ile ilçe arasındaki idari birim. Etiyopya''da ve Kenya''nın bir bölümünde dolu, ötekilerde boş'),
('bolge_ozet', 'gecim_kusagi', 'FEWS NET geçim kuşağının İngilizce adı. Kuşağa bölünmeyen ülkede boş'),
('bolge_ozet', 'aclik_duzeyi', 'Gözlenen açlık düzeyi, 1 ile 5 arası: 1 asgari, 2 sıkıntılı, 3 kriz, 4 acil durum, 5 kıtlık. Tahmin değil gözlem. Nedenini söylemez'),
('bolge_ozet', 'krizde', 'Doğruysa düzey {kriz_duzey} ve üstü. Yalnız yardım hesaba katılarak verilmiş düzey krizde sayılmaz'),
('bolge_ozet', 'yardim_dahil', 'Doğruysa düzey, dağıtılan yardım hesaba katılarak verilmiş. Yardımsız düzeyi yayımlanmamış'),
('bolge_ozet', 'gozlem_ayi', 'Açlık düzeyinin gözlendiği ay (ayın ilk günü yazar). Düzey her söylendiğinde bu ay da söylenir'),
('bolge_ozet', 'aclik_hali', 'Açlık verisinin hali. Ülkenin en yeni gözlemi taze sayılır'),
('bolge_ozet', 'tahmin_duzeyi', 'Bugünü kapsayan tahmin düzeyi. Gözlem değildir, gözlemle karıştırılmaz. Tahmin yoksa boş'),
('bolge_ozet', 'tahmin_baslangic', 'Tahmin döneminin ilk günü'),
('bolge_ozet', 'tahmin_bitis', 'Tahmin döneminin son günü'),
('bolge_ozet', 'su_hali', 'Su noktası kaydının hali: taze, eski, yok ya da çelişkili. Suyun olup olmadığını değil kaydın yaşını anlatır'),
('bolge_ozet', 'su_yasi', 'En yeni su kaydının yaşı, bütün kaynaklar birlikte: 0-3 yıl, 3-5 yıl, 5+ yıl, tarihsiz, yok. Sınırlar {su_yil} ve {su_eski_yil} yıl'),
('bolge_ozet', 'su_son_tarih', 'Bölgedeki en yeni su noktası kaydının tarihi, bütün kaynaklar birlikte'),
('bolge_ozet', 'su_nokta_sayisi', 'Bölgedeki ayrı su noktası sayısı, iki kaynakta da olan bir kez sayılır. Kayıt yoksa boş, bu orada su yok demek değildir'),
('bolge_ozet', 'su_kurum_sayisi', 'Bölgedeki su kayıtlarını bildiren ayrı kurum sayısı. Kurum adı yazmayan kaynak sayılmaz'),
('bolge_ozet', 'su_yasi_toplu_haric', 'su_yasi ile aynı, toplu görünen kayıtlar çıkarılınca (aynı dakikada {toplu_en_az} ve daha çok nokta değiştirilmiş)'),
('bolge_ozet', 'su_yasi_izni_acik', 'su_yasi ile aynı, yalnız yayın izni açık kaynaklarla'),
('bolge_ozet', 'su_son_tarih_izni_acik', 'Yayın izni açık kaynaklardaki en yeni su kaydının tarihi'),
('bolge_ozet', 'su_izin', 'Su kaynaklarından biri bile izin bekliyorsa bekliyor. Kayıt yoksa boş'),
('bolge_ozet', 'sinir_notu', 'Komşu ülkenin izlediği ama bu bölgeye düşen kuyular varsa not. Su yaşını değiştirmez'),
('bolge_ozet', 'fiyat_hali', 'Temel tahıl fiyatının hali. {fiyat_ay} aydan eskiyse eski, {fiyat_yok_ay} aydan eskiyse yok'),
('bolge_ozet', 'fiyat_urunu', 'Fiyatı yazılan temel tahıl: beyaz mısır, kırmızı sorgum ya da sorgum'),
('bolge_ozet', 'fiyat_kg', 'Bir kilogramın perakende fiyatı, ülkenin parasıyla. Yoksa boş, sıfır değil'),
('bolge_ozet', 'fiyat_para', 'Fiyatın para birimi (KES, ETB, SOS, UGX, NGN)'),
('bolge_ozet', 'fiyat_ayi', 'Fiyatın ait olduğu ay (ayın ilk günü yazar)'),
('bolge_ozet', 'fiyat_yasi_ay', 'Fiyat kaç aylık, ölçü gününe göre'),
('bolge_ozet', 'fiyat_yillik_degisim', 'Aynı pazarda geçen yılın aynı ayına göre değişim, yüzde. Geçen yılın fiyatı yoksa boş'),
('bolge_ozet', 'fiyat_pazari', 'Fiyatın alındığı pazar. Bölgenin içinde olmayabilir'),
('bolge_ozet', 'fiyat_pazar_km', 'Pazarın bölgenin ortasına uzaklığı, kilometre. {pazar_km} km''den uzak pazar kullanılmaz'),
('bolge_ozet', 'fiyat_kaynagi', 'Fiyatın kaynağı: WFP ya da FEWS NET'),
('bolge_ozet', 'fiyat_kurumu', 'Fiyatı derleyen kurum'),
('bolge_ozet', 'fiyat_izin', 'Fiyatın yayın izni: açık ya da bekliyor. Fiyat yoksa boş'),
('bolge_ozet', 'fiyat_son_bilinen_ay', 'Yalnız fiyat çok eski olduğu için yok sayıldıysa dolu: son fiyatın ayı. Fiyatın kendisi yazılmaz'),
('bolge_ozet', 'fiyat_notu', 'Fiyatın nereden geldiği ya da neden olmadığı, okunur cümle. Uzaklık sınırının zayıf olduğu ülkede bunu da yazar'),
('bolge_ozet', 'nufus', 'Bölgede yaşayan kişi sayısı, tahmin: GHS-POP R2023A (Avrupa Komisyonu JRC) ızgarasının bölge sınırına göre toplamı, tam sayı. Aç ya da susuz kişi sayısı değildir. Boşsa bilinmiyor, 0 ise ızgarada yaşayan görünmüyor'),
('bolge_ozet', 'nufus_yili', 'Nüfus tahmininin yılı. Gözlem değil projeksiyondur'),
('bolge_ozet', 'nufus_guvensiz', 'Doğruysa bölge {nufus_kucuk_km2} kilometrekareden küçük, çoğu kasaba: nüfus tahmini güvenilir değil'),
('bolge_ozet', 'kuraklik_hali', 'Kuraklık değerinin hali. {kuraklik_ay} aydan eskiyse eski'),
('bolge_ozet', 'kuraklik_ayi', 'Kuraklık değerinin ayı (ayın ilk günü yazar), değer bu ayla biten dönemi anlatır'),

('veri_durumu', '', 'Bölge ve konu başına tek satır, her bölgede dört satır: açlık, su, fiyat, kuraklık. Verinin taze, eski, yok ya da çelişkili olduğunu ve nedenini söyler'),
('veri_durumu', 'tarih', 'Verinin tarihi. Açlıkta gözlem ayı, suda en yeni kayıt, fiyatta ve kuraklıkta ay. Hal yok ise boş'),
('veri_durumu', 'son_bilinen_tarih', 'Yalnız değer çok eski olduğu için yok sayıldıysa dolu: o eski değerin tarihi'),

('su_kaydi', '', 'Bölge ve su kaynağı başına tek satır. Kaydı olmayan kaynak da satır olarak durur, su_yasi yok yazar ve sayılar boştur. Bir ilin sayısı satırlar toplanarak bulunur'),
('su_kaydi', 'kaynak', 'Su kaynağı: WPdx, GRID3'),
('su_kaydi', 'su_yasi', 'Bu kaynaktaki en yeni kaydın yaşı: 0-3 yıl, 3-5 yıl, 5+ yıl, tarihsiz, yok'),
('su_kaydi', 'kayit_sayisi', 'Kayıt sayısı. Kayıt yoksa boş, bu orada su yok demek değildir'),
('su_kaydi', 'nokta_sayisi', 'Ayrı su noktası sayısı'),
('su_kaydi', 'en_yeni_tarih', 'En yeni kaydın tarihi'),
('su_kaydi', 'en_yeni_tarih_toplu_haric', 'Toplu görünen kayıtlar çıkarılınca en yeni tarih'),
('su_kaydi', 'toplu_kayit', 'Aynı dakikada {toplu_en_az} ve daha çok nokta değiştirilmiş kayıt sayısı, tek tek gezilmiş olması zor. Sıfır, toplu kayıt yok demektir'),
('su_kaydi', 'ortak_nokta', 'Başka bir kaynakta da 100 metre içinde olan nokta sayısı. İki kaynak toplanırken bu kadarı çıkarılır'),
('su_kaydi', 'su_var_yazan', 'Kaynağın "su var" yazdığı nokta sayısı, noktanın son kaydına göre. Kaynak durumu hiç yazmıyorsa boş'),
('su_kaydi', 'su_yok_yazan', 'Kaynağın "su yok" yazdığı nokta sayısı. Sıfır, böyle yazan nokta yok demektir. Kaynak durumu hiç yazmıyorsa boş'),
('su_kaydi', 'durumu_bilinmeyen', 'Kaynağın durumunu bilinmiyor yazdığı nokta sayısı. Kaynak durumu hiç yazmıyorsa boş'),
('su_kaydi', 'kurumlar', 'Kaydı bildiren kurumların adları'),

('pazar_fiyati', '', 'Pazar, ürün ve ay başına fiyat, son {fiyat_yok_ay} ay. Bir pazarın iki ayını kıyaslamak için. Serinin tamamı daha eskiyse tek satır kalır: fiyat boş, hal yok'),
('pazar_fiyati', 'il', 'Pazarın içinde olduğu bölgenin ili. Pazar hiçbir bölgeye düşmüyorsa boş'),
('pazar_fiyati', 'pazar', 'Pazarın adı, kaynağın yazışıyla (Shashemene, Lodwar)'),
('pazar_fiyati', 'pazar_no', 'Pazarın kaynaktaki numarası'),
('pazar_fiyati', 'bolge_no', 'Pazarın içinde olduğu bölge. Hiçbir bölgeye düşmüyorsa boş'),
('pazar_fiyati', 'kaynak', 'Fiyatın kaynağı: WFP ya da FEWS NET. Aynı pazar iki kaynakta da olabilir, karıştırılmaz'),
('pazar_fiyati', 'kurum', 'Fiyatı derleyen kurum'),
('pazar_fiyati', 'urun', 'Ürünün kaynaktaki İngilizce adı, örnek: Maize (white), Maize Grain (White)'),
('pazar_fiyati', 'urun_grubu', 'Ürünün Türkçe ortak adı: beyaz mısır, kırmızı sorgum, sorgum. Öteki ürünlerde boş'),
('pazar_fiyati', 'mense', 'Ürünün menşei: yerel, ithal, yerel ya da ithal'),
('pazar_fiyati', 'tur', 'Fiyat türü: perakende ya da toptan. İkisi karıştırılmaz'),
('pazar_fiyati', 'birim', 'Fiyatın birimi: kg ya da litre'),
('pazar_fiyati', 'satis_birimi', 'Kaynakta fiyatın verildiği birim, örnek: 100 KG. fiyat sütunu bundan bir kilograma çevrilmiştir'),
('pazar_fiyati', 'para', 'Para birimi'),
('pazar_fiyati', 'hal', 'Satırdaki fiyatın hali: {fiyat_ay} aya kadar taze, sonra eski, {fiyat_yok_ay} aydan eskiyse yok'),
('pazar_fiyati', 'en_yeni', 'Doğruysa bu satır o pazar ve ürünün en yeni fiyatı'),
('pazar_fiyati', 'ay', 'Fiyatın ayı (ayın ilk günü yazar). Hal yok ise boş'),
('pazar_fiyati', 'fiyat', 'Bir kilogramın ya da litrenin fiyatı. Yoksa boş, sıfır değil'),
('pazar_fiyati', 'gecen_yil_fiyati', 'Aynı pazar, ürün ve fiyat türünün geçen yıl aynı aydaki fiyatı. Kaynakta yoksa boş'),
('pazar_fiyati', 'yillik_degisim', 'Geçen yılın aynı ayına göre değişim, yüzde. Artı artış, eksi düşüş. Geçen yılın fiyatı yoksa boş'),
('pazar_fiyati', 'son_fiyat_ayi', 'O pazar ve ürünün en son fiyat ayı, fiyat yok sayılsa da yazar'),
('pazar_fiyati', 'neden', 'Fiyatın neden yok sayıldığı ya da neden kıyaslanamadığı. Pazar uzaklığı sınırının zayıf olduğu ülkede bunu da yazar'),

('su_fiyati', '', 'İzlenen sondaj kuyularında 200 litre suyun kuyu başı fiyatı, il ve çeyrek başına. Kır ve kent ayrımı yok, kırsal fiyat diye verilemez. Kaydı olmayan ülkede tek satır vardır, hal yok yazar'),
('su_fiyati', 'il', 'İl, FEWS NET''in yazışıyla (Bakool, Lower Shabelle). Ülkenin hiç kaydı yoksa boş'),
('su_fiyati', 'ceyrek', 'Çeyreğin ilk günü: 2026-07-01, Temmuz-Eylül 2026 demektir'),
('su_fiyati', 'ceyrek_adi', 'Çeyreğin okunur adı: 2026 Ç3, Temmuz-Eylül 2026'),
('su_fiyati', 'kuyu_sayisi', 'O çeyrekte fiyatı olan kuyu sayısı'),
('su_fiyati', 'fiyat_dolar_200l', '200 litrenin fiyatı, ABD doları, kuyuların ortancası. Yoksa boş'),
('su_fiyati', 'kiyaslanan_kuyu', 'Bir önceki çeyrekte de fiyatı olan kuyu sayısı. Değişim yalnız bunlardan hesaplanır'),
('su_fiyati', 'artan_kuyu', 'Kıyaslanan kuyulardan fiyatı artanların sayısı'),
('su_fiyati', 'azalan_kuyu', 'Kıyaslanan kuyulardan fiyatı düşenlerin sayısı'),
('su_fiyati', 'ceyreklik_degisim', 'Aynı kuyularda bir önceki çeyreğe göre değişimin ortancası, yüzde. Sıfır, fiyat değişmedi demektir. Kıyas yoksa boş'),
('su_fiyati', 'yillik_degisim', 'Aynı kuyularda geçen yılın aynı çeyreğine göre değişimin ortancası, yüzde. Kıyas yoksa boş'),

('kuraklik_aylik', '', 'FEWS NET bölgesi ve ay başına kuraklık, yağış ve sıcaklık. Değer iklim ilçelerinden alan payıyla aktarılmıştır'),
('kuraklik_aylik', 'ay', 'Ay (ayın ilk günü yazar): 2026-09-01, Temmuz-Eylül 2026''nın SPEI-3 değerini taşır. Bölgenin değeri hiç yoksa boş'),
('kuraklik_aylik', 'hal', 'Kuraklık değerinin hali: {kuraklik_ay} aya kadar taze, sonra eski, değer yoksa yok'),
('ilce_kuraklik', '', 'Resmi ilçe (OCHA sınırı) ve ay başına kuraklık, yağış ve sıcaklık. İlçe sorusu buradan, bölge sorusu kuraklik_aylik''ten cevaplanır'),
('ilce_kuraklik', 'ilce_kodu', 'OCHA''nın ilçe kodu'),
('ilce_kuraklik', 'il', 'İlçenin bağlı olduğu il, OCHA''nın yazışıyla. FEWS NET''in yazışından farklı olabilir'),
('ilce_kuraklik', 'ilce', 'İlçenin adı, OCHA''nın yazışıyla'),
('ilce_kuraklik', 'ay', 'Ay (ayın ilk günü yazar): 2026-09-01, Temmuz-Eylül 2026''nın SPEI-3 değerini taşır. İlçenin değeri hiç yoksa boş'),
('ilce_kuraklik', 'hal', 'Kuraklık değerinin hali: {kuraklik_ay} aya kadar taze, sonra eski, değer yoksa yok'),

('ipc_aclik', '', 'IPC açlık analizi, ayrı kaynak. FEWS NET''in düzeyleriyle birleştirilmez. Burada olmayan alan incelenmemiştir, sorun yok demek değildir. Kullanılmayan ülkede tek satır vardır, hal yok yazar'),
('ipc_aclik', 'ust_alan', 'Alanın bağlı olduğu üst alan. Kaynakta yoksa boş'),
('ipc_aclik', 'alan', 'IPC''nin incelediği alanın adı'),
('ipc_aclik', 'analiz_ayi', 'Analizin yapıldığı ay'),
('ipc_aclik', 'donem', 'Dönem: şimdiki, birinci tahmin ya da ikinci tahmin. Yalnız şimdiki gözlemdir'),
('ipc_aclik', 'baslangic', 'Dönemin ilk günü'),
('ipc_aclik', 'bitis', 'Dönemin son günü'),
('ipc_aclik', 'hal', 'Dönem bitmediyse taze, bittiyse eski, ülkede veri yoksa yok'),
('ipc_aclik', 'kisi_sayisi', 'İncelenen kişi sayısı'),
('ipc_aclik', 'duzey1_kisi', '1. düzeydeki kişi sayısı. Kaynakta yazmıyorsa boş'),
('ipc_aclik', 'duzey2_kisi', '2. düzeydeki kişi sayısı. Kaynakta yazmıyorsa boş'),
('ipc_aclik', 'duzey3_kisi', '3. düzeydeki (kriz) kişi sayısı. Kaynakta yazmıyorsa boş'),
('ipc_aclik', 'duzey4_kisi', '4. düzeydeki (acil durum) kişi sayısı. Kaynakta yazmıyorsa boş'),
('ipc_aclik', 'duzey5_kisi', '5. düzeydeki (felaket) kişi sayısı. Kaynakta yazmıyorsa boş'),
('ipc_aclik', 'duzey3_ustu_kisi', '3, 4 ve 5. düzeydeki kişilerin toplamı. Ötekilerle bir daha toplanmaz'),
('ipc_aclik', 'duzey3_ustu_yuzde', '3. düzey ve üstündeki kişilerin yüzdesi'),
('ipc_aclik', 'neden', 'Dönemin gözlem mi tahmin mi olduğu ya da verinin neden olmadığı. Açlığın nedenini söylemez'),

('kaynak_durumu', '', 'Ülke ve kaynak başına tek satır: ülkenin tamamında kaç kayıt var, en yenisi ne zaman, kaynak kullanılıyor mu. "Kayıtlar nerede bitiyor" sorusu buradan cevaplanır'),
('kaynak_durumu', 'konu', 'Verinin konusu: açlık, su, fiyat, su fiyatı ya da kuraklık. Çatışma ve neden verisi yoktur'),
('kaynak_durumu', 'hal', 'Ülkedeki en yeni kaydın hali: taze, eski ya da yok. Taze olması her bölgede taze kayıt olduğu anlamına gelmez, bölge için veri_durumu görünümüne bakılır'),
('kaynak_durumu', 'kayit_sayisi', 'Ülkedeki kayıt sayısı, bölgeye düşmeyenler dahil. Kaynak yoksa boş'),
('kaynak_durumu', 'bolgeye_dusmeyen_kayit', 'Yeri hiçbir FEWS NET bölgesine düşmeyen su kaydı sayısı. Yoksa ya da konu su değilse boş'),
('kaynak_durumu', 'tarihsiz_kayit', 'Tarihi bilinmeyen su kaydı sayısı. Yoksa ya da konu su değilse boş'),
('kaynak_durumu', 'su_durumu_yazan_kayit', 'Suyun var ya da yok olduğunu yazan kayıt sayısı. Sıfırsa kaynak durumu hiç yazmıyor. Konu su değilse boş'),
('kaynak_durumu', 'indirme_gunu', 'Dosyanın indirildiği gün'),
('kaynak_durumu', 'olcu_gunu', 'Bütün yaşların hesaplandığı gün. Bugün denince bu gün anlaşılır'),
('kaynak_durumu', 'neden', 'Kaynağın neden kullanılmadığı ya da neyi söylemediği'),

('aktarma', '', 'Değerin bölgeye nasıl taşındığı: doğrudan, en yakın pazardan ya da alan payıyla. Değeri yok olan fiyat ve kuraklık için satır yoktur'),
('aktarma', 'yontem', 'Taşıma yöntemi, okunur cümle'),
('aktarma', 'uzaklik_km', 'Fiyatta pazarın bölgeye uzaklığı, kilometre. Öteki konularda boş'),
('aktarma', 'alan_payi', 'Kuraklıkta bölgenin yüzde kaçının iklim ilçeleriyle örtüştüğü. Öteki konularda boş'),
('aktarma', 'uyari', 'Fiyat aktarımının gerekçesi bu ülkede zayıfsa nedeni. Değilse boş'),

('veri_uyarisi', '', 'Kaynak verideki kusurlar: temizlikte elenen, düzeltilen, işaretlenen ya da testin yakaladığı satırlar, yer, kaynak ve tür başına sayılmış. Hiç satır olmaması verinin kusursuz olduğunu kanıtlamaz'),
('veri_uyarisi', 'il', 'Kusurun olduğu il. Boşsa yeri bilinmiyor ya da ülkenin geneline ait, il sorusunda bu satırlara da bakılır'),
('veri_uyarisi', 'bolge_no', 'Yalnız tek bir bölge etkilenmişse dolu. Boşsa il düzeyindeki satıra bakılır'),
('veri_uyarisi', 'konu', 'Kusurun konusu: açlık, su, kuraklık, fiyat ya da sınır. Kuyu başı su fiyatı fiyat konusundadır'),
('veri_uyarisi', 'kaynak', 'Kusurun olduğu kaynak'),
('veri_uyarisi', 'donem', 'Etkilenen en yeni gün ya da ay. Kusurun dönemi yoksa boş'),
('veri_uyarisi', 'uyari_turu', 'Kusurun türü, örnek: gelecek tarih, toplu tarih, fiyat sıçraması. bilinen yazıyorsa incelenmiş ve olağan ya da görünümlerdeki değerlerden eski dönemin kusurudur, türü açıklamada yazar'),
('veri_uyarisi', 'aciklama', 'Hangi değerin neden kuşkulu olduğu, ne kadar satırı etkilediği ve ne yapıldığı, okunur tek cümle'),
('veri_uyarisi', 'satir_sayisi', 'Etkilenen satır sayısı'),

('sozluk', '', 'Bütün görünümlerin ve sütunların açıklaması. Bir sütunun ne demek olduğu buradan okunur'),
('sozluk', 'gorunum', 'Görünümün adı'),
('sozluk', 'sutun', 'Sütunun adı. Boşsa satır görünümün kendisini anlatır'),
('sozluk', 'sira', 'Sütunun görünümdeki sırası. 0 görünümün kendisidir'),
('sozluk', 'tur', 'Sütunun veri türü'),
('sozluk', 'aciklama', 'Türkçe açıklama');
UPDATE acik a SET metin = e.metin FROM temiz.ek_aciklama e WHERE (e.gorunum, e.sutun) = (a.gorunum, a.sutun);

DO $$
DECLARE k record; s record; m text;
BEGIN
  FOR k IN SELECT a.* FROM acik a WHERE a.gorunum <> '*' AND NOT EXISTS (SELECT 1 FROM hazir.sozluk z WHERE z.gorunum = a.gorunum AND coalesce(z.sutun, '') = a.sutun) LOOP RAISE EXCEPTION 'açıklaması yazılan ama olmayan sütun: %.%', k.gorunum, k.sutun; END LOOP;
  FOR k IN SELECT z.gorunum, z.sutun, coalesce(o.metin, g.metin) metin FROM hazir.sozluk z LEFT JOIN acik o ON o.gorunum = z.gorunum AND o.sutun = coalesce(z.sutun, '') LEFT JOIN acik g ON g.gorunum = '*' AND g.sutun = z.sutun WHERE coalesce(o.metin, g.metin) IS NOT NULL LOOP
    m := k.metin;
    FOR s IN SELECT j.key, j.value FROM temiz.ayar a, jsonb_each_text(to_jsonb(a)) j LOOP m := replace(m, '{' || s.key || '}', coalesce(s.value, '')); END LOOP;
    IF m LIKE '%{%' THEN RAISE EXCEPTION 'açıklamada ayarda olmayan ad: %', m; END IF;
    IF k.sutun IS NULL THEN EXECUTE format('COMMENT ON VIEW hazir.%I IS %L', k.gorunum, m); ELSE EXECUTE format('COMMENT ON COLUMN hazir.%I.%I IS %L', k.gorunum, k.sutun, m); END IF;
  END LOOP;
END $$;
