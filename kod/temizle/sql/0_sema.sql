-- Temiz katmanın türleri, çevirme işlevleri ve tabloları.
-- Kural (Lab 1): anlaşılmayan değer 0 ya da boş olmaz, hata verir ve kurulum durur. Boş değer boş (NULL) kalır.
CREATE TYPE temiz.izin     AS ENUM ('açık', 'bekliyor');
CREATE TYPE temiz.durum    AS ENUM ('su var', 'su yok', 'bilinmiyor');
CREATE TYPE temiz.aclik_turu AS ENUM ('gözlem', 'yakın tahmin', 'uzak tahmin');
CREATE TYPE temiz.fiyat_turu AS ENUM ('perakende', 'toptan');
CREATE DOMAIN temiz.sayi AS double precision CHECK (VALUE <> 'NaN' AND VALUE <> 'Infinity' AND VALUE <> '-Infinity');
CREATE DOMAIN temiz.duzey AS smallint CHECK (VALUE BETWEEN 1 AND 5);

-- Sözlükte olmayan değer hata verir: "anlaşılmayan durum: Maybe (WPdx)"
CREATE FUNCTION temiz.cevir(deger text, sozluk jsonb, ne text) RETURNS text LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
  IF deger IS NULL THEN RETURN NULL; END IF;
  IF NOT sozluk ? deger THEN RAISE EXCEPTION 'anlaşılmayan %: "%"', ne, deger; END IF;
  RETURN sozluk ->> deger;
END $$;

-- Satış birimini çözer: "100 KG", "500_g", "2.7 KG", "200_L". Ağırlık kilograma, hacim litreye çevrilir.
-- Adet, demet, gündelik gibi çevrilemeyenler ayarda tek tek yazılıdır, atılır. İkisine de uymayan birim hatadır.
CREATE FUNCTION temiz.birim_coz(ham text, atilan text[], OUT birim text, OUT kat double precision) LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE p text[] := regexp_match(lower(replace(ham, '_', ' ')), '^(?:(\d+(?:\.\d+)?) )?(kg|g|l|ml)$');
BEGIN
  IF p IS NOT NULL THEN
    kat := coalesce(p[1]::double precision, 1) * CASE WHEN p[2] IN ('g', 'ml') THEN 0.001 ELSE 1 END;
    birim := CASE WHEN p[2] IN ('kg', 'g') THEN 'kg' ELSE 'litre' END;
    IF kat <= 0 THEN RAISE EXCEPTION 'birim sıfır olamaz: "%"', ham; END IF;
  ELSIF NOT ham = ANY (atilan) THEN RAISE EXCEPTION 'anlaşılmayan birim: "%"', ham;
  END IF;
END $$;

CREATE TABLE temiz.ayar (olcu_gunu date NOT NULL, su_yil int NOT NULL, su_eski_yil int NOT NULL, fiyat_ay int NOT NULL, fiyat_yok_ay int NOT NULL, fiyat_guncel_ay int NOT NULL, kuraklik_ay int NOT NULL, aclik_en_yeni boolean NOT NULL, kriz_duzey int NOT NULL,
  pazar_km double precision NOT NULL, ayri_yer_km double precision NOT NULL, iklim_en_az_pay double precision NOT NULL, nufus_kucuk_km2 double precision NOT NULL, celiski_puan double precision NOT NULL, celiski_kat double precision NOT NULL, supheli_kat double precision NOT NULL,
  su_fiyat_ust double precision, su_oncelik text[] NOT NULL, toplu_en_az int NOT NULL, toplu_gun jsonb NOT NULL, atilan_birim text[] NOT NULL, atilan_belge text NOT NULL, il text,
  CHECK (fiyat_guncel_ay <= fiyat_ay AND fiyat_ay < fiyat_yok_ay), CHECK (su_yil < su_eski_yil));
CREATE TABLE temiz.ulke  (kod text PRIMARY KEY, ad text UNIQUE NOT NULL, kullanma jsonb NOT NULL, yok jsonb NOT NULL, pazar_notu text, geom geometry(MultiPolygon, 4326));
CREATE TABLE temiz.yore   (ulke text REFERENCES temiz.ulke, ilce text, yore text NOT NULL, PRIMARY KEY (ulke, ilce));
CREATE TABLE temiz.il_esi (ulke text REFERENCES temiz.ulke, kaynaktaki_ad text, il text NOT NULL, PRIMARY KEY (ulke, kaynaktaki_ad));
CREATE TABLE temiz.temel_urun (ulke text REFERENCES temiz.ulke, sira int, grup text, PRIMARY KEY (ulke, sira));
CREATE TABLE temiz.urun_esi (kaynak text, urun text, grup text NOT NULL, PRIMARY KEY (kaynak, urun));

CREATE TABLE temiz.ilce  (kod text PRIMARY KEY, ulke text NOT NULL REFERENCES temiz.ulke, il text NOT NULL, ad text NOT NULL, geom geometry(MultiPolygon, 4326) NOT NULL);
CREATE TABLE temiz.bolge (bolge_no text PRIMARY KEY, ulke text NOT NULL REFERENCES temiz.ulke, bolge_adi text NOT NULL, il text NOT NULL, ara_birim text, ilce text, gecim_kusagi text,
  geom geometry(MultiPolygon, 4326) NOT NULL);

CREATE TABLE temiz.aclik (ulke text NOT NULL REFERENCES temiz.ulke, birim_no text NOT NULL, birim_adi text NOT NULL, kamp boolean NOT NULL, tur temiz.aclik_turu NOT NULL, rapor_ayi date NOT NULL,
  baslangic date NOT NULL, bitis date NOT NULL, duzey temiz.duzey NOT NULL, yardim_dahil boolean NOT NULL, kurum text NOT NULL, izin temiz.izin NOT NULL,
  PRIMARY KEY (birim_no, tur, rapor_ayi, yardim_dahil));

-- Her su kaydı bir satır. İzleme kaynağında (temiz.izleme_kaynagi) satır bir ziyarettir, kuyu nokta sütunundan sayılır.
CREATE TABLE temiz.su_kaydi (kaynak text NOT NULL, ulke text NOT NULL REFERENCES temiz.ulke, kayit_no text NOT NULL, nokta text NOT NULL, tarih_ham date, tarih date, dakika timestamp, toplu boolean NOT NULL DEFAULT false, durum temiz.durum, kurum text,
  izin temiz.izin NOT NULL, olasi_kopya boolean NOT NULL, not_ text, ortak boolean NOT NULL DEFAULT false, konum_ham geometry(Point, 4326), konum geometry(Point, 4326), bolge_no text REFERENCES temiz.bolge, PRIMARY KEY (kaynak, ulke, kayit_no));
-- Kuyu başı su fiyatı ve aşağıdaki üç tablo açık depoda boş kalır: yalnız yayın izni olmayan kaynaklarca doldurulur (3a_bekleyen.sql, açık depoda yoktur).
CREATE TABLE temiz.izleme_kaynagi (kaynak text PRIMARY KEY);
CREATE TABLE temiz.ek_kaynak   (tablo text, konu text, kaynak text, PRIMARY KEY (tablo, konu));        -- hazir.kaynak_durumu'na eklenecek kaynaklar
CREATE TABLE temiz.ek_aciklama (gorunum text, sutun text, metin text NOT NULL, PRIMARY KEY (gorunum, sutun));   -- hazir.sozluk'ta genel açıklamanın yerine geçer
CREATE TABLE temiz.kuyu_fiyati (ulke text NOT NULL REFERENCES temiz.ulke, kaynak text NOT NULL, kuyu text NOT NULL, tarih date NOT NULL, bolge_adi text NOT NULL, ham_il text, fiyat_ham temiz.sayi, fiyat_usd_200l temiz.sayi CHECK (fiyat_usd_200l > 0), izin temiz.izin NOT NULL);

CREATE TABLE temiz.pazar (pazar_no text PRIMARY KEY, kaynak text NOT NULL, ulke text NOT NULL REFERENCES temiz.ulke, ad text NOT NULL, konum geometry(Point, 4326), bolge_no text REFERENCES temiz.bolge);
CREATE TABLE temiz.fiyat (pazar_no text NOT NULL REFERENCES temiz.pazar, kaynak text NOT NULL, kurum text NOT NULL, izin temiz.izin NOT NULL, urun text NOT NULL, mense text NOT NULL, tur temiz.fiyat_turu NOT NULL, para text NOT NULL,
  satis_birimi text NOT NULL, birim text NOT NULL CHECK (birim IN ('kg', 'litre')), ay date NOT NULL CHECK (extract(day FROM ay) = 1), fiyat temiz.sayi NOT NULL CHECK (fiyat > 0), supheli text,
  PRIMARY KEY (pazar_no, urun, mense, tur, para, satis_birimi, kurum, ay));

CREATE TABLE temiz.iklim (ilce_no text NOT NULL, ulke text NOT NULL REFERENCES temiz.ulke, ay date NOT NULL, spei3 temiz.sayi, spei12 temiz.sayi, yagis_mm temiz.sayi, sicaklik_c temiz.sayi, toprak_nemi temiz.sayi, PRIMARY KEY (ilce_no, ay));
CREATE TABLE temiz.iklim_payi (hedef text NOT NULL, tur text NOT NULL CHECK (tur IN ('bölge', 'ilçe')), ilce_no text NOT NULL, pay double precision NOT NULL, PRIMARY KEY (tur, hedef, ilce_no));

CREATE TABLE temiz.ipc (ulke text NOT NULL REFERENCES temiz.ulke, analiz date NOT NULL, ust_alan text, alan text NOT NULL, donem text NOT NULL CHECK (donem IN ('şimdiki', 'birinci tahmin', 'ikinci tahmin')), baslangic date NOT NULL, bitis date NOT NULL,
  kisi bigint, d1 bigint, d2 bigint, d3 bigint, d4 bigint, d5 bigint, d3_ustu bigint, pay_d3_ustu temiz.sayi, izin temiz.izin NOT NULL);

CREATE TABLE temiz.konum_siniri (kaynak text PRIMARY KEY, km double precision NOT NULL);
CREATE TABLE temiz.bilinen (test text, kaynak text, adet int NOT NULL, PRIMARY KEY (test, kaynak));
CREATE TABLE temiz.bilinen_uyari (konu text, tur text, kaynak text, ulke text, adet int NOT NULL, PRIMARY KEY (konu, tur, kaynak, ulke));   -- yalnız hazir.veri_uyarisi'nda "bilinen" yazdırır, hiçbir testi gevşetmez
CREATE TABLE temiz.test (test text, kaynak text, aciklama text NOT NULL, PRIMARY KEY (test, kaynak));
CREATE TABLE temiz.ihlal (test text NOT NULL, kaynak text NOT NULL, ornek text, FOREIGN KEY (test, kaynak) REFERENCES temiz.test);
CREATE TABLE temiz.test_sonucu (test text NOT NULL, kaynak text NOT NULL, bulunan bigint NOT NULL, izinli bigint NOT NULL, gecti boolean GENERATED ALWAYS AS (bulunan <= izinli) STORED, aciklama text NOT NULL, ornek text, PRIMARY KEY (test, kaynak));

-- Dizinler baştan kurulur: güncellenmiş tabloya sonradan kurulan dizini aynı işlem kullanamıyor, arama satır satıra dönüyor.
CREATE INDEX su_konum ON temiz.su_kaydi USING gist (konum);
CREATE INDEX pazar_konum ON temiz.pazar USING gist (konum);
CREATE INDEX fiyat_urun ON temiz.fiyat (urun, ay);
