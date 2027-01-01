-- Hazır katmanın tabloları (hazir_tablo). Ajan bunları görmez, 2_gorunumler.sql'deki görünümleri görür.
-- Harita kesişimleri ve en yakın pazar burada bir kez hesaplanır. Kural: "yok" hiçbir yerde sıfır değil, değer boş (NULL) ve hal "yok" olur.
CREATE TYPE hazir_tablo.hal    AS ENUM ('taze', 'eski', 'yok', 'çelişkili');          -- dört halden başkası yazılamaz
CREATE TYPE hazir_tablo.konu   AS ENUM ('açlık', 'su', 'fiyat', 'kuraklık');
CREATE TYPE hazir_tablo.su_yasi AS ENUM ('0-3 yıl', '3-5 yıl', '5+ yıl', 'tarihsiz', 'yok');

CREATE FUNCTION hazir_tablo.yas(kayit bigint, son date) RETURNS hazir_tablo.su_yasi LANGUAGE sql STABLE AS $$
  SELECT (CASE WHEN coalesce(kayit, 0) = 0 THEN 'yok' WHEN son IS NULL THEN 'tarihsiz' WHEN son >= olcu_gunu - make_interval(years => su_yil) THEN '0-3 yıl'
    WHEN son >= olcu_gunu - make_interval(years => su_eski_yil) THEN '3-5 yıl' ELSE '5+ yıl' END)::hazir_tablo.su_yasi FROM temiz.ayar $$;

-- ---- su: bölge x kaynak. Ülkede dosyası olan her kaynak için satır vardır, kaydı yoksa sayılar boş kalır. ----
CREATE TABLE hazir_tablo.su_kaydi AS
WITH k AS (SELECT DISTINCT ulke, kaynak FROM temiz.su_kaydi UNION SELECT kod, 'WPdx' FROM temiz.ulke),
son AS (SELECT DISTINCT ON (kaynak, ulke, nokta) kaynak, bolge_no, durum, ortak FROM temiz.su_kaydi WHERE bolge_no IS NOT NULL ORDER BY kaynak, ulke, nokta, tarih DESC NULLS LAST, kayit_no),   -- aynı kuyunun son hali
n AS (SELECT kaynak, bolge_no, count(*) nokta, count(*) FILTER (WHERE durum = 'su var') su_var, count(*) FILTER (WHERE durum = 'su yok') su_yok, count(*) FILTER (WHERE durum = 'bilinmiyor') bilinmiyor, count(durum) durumlu, count(*) FILTER (WHERE ortak) ortak FROM son GROUP BY 1, 2),
s AS (SELECT kaynak, bolge_no, count(*) kayit, min(tarih) ilk, max(tarih) son, max(tarih) FILTER (WHERE NOT toplu) son_toplusuz, count(*) FILTER (WHERE tarih IS NULL) tarihsiz, count(*) FILTER (WHERE toplu) toplu, count(DISTINCT kurum) kurum, string_agg(DISTINCT kurum, '; ' ORDER BY kurum) kurumlar, max(izin) izin
      FROM temiz.su_kaydi WHERE bolge_no IS NOT NULL GROUP BY 1, 2)
SELECT b.bolge_no, b.ulke, k.kaynak, hazir_tablo.yas(s.kayit, s.son) yas, s.kayit, n.nokta, s.ilk, s.son, s.son_toplusuz, s.tarihsiz, s.toplu, n.ortak, CASE WHEN n.durumlu > 0 THEN n.su_var END su_var, CASE WHEN n.durumlu > 0 THEN n.su_yok END su_yok,
  CASE WHEN n.durumlu > 0 THEN n.bilinmiyor END bilinmiyor, nullif(s.kurum, 0) kurum, s.kurumlar, s.izin
FROM temiz.bolge b JOIN k USING (ulke) LEFT JOIN s ON (s.kaynak, s.bolge_no) = (k.kaynak, b.bolge_no) LEFT JOIN n ON (n.kaynak, n.bolge_no) = (k.kaynak, b.bolge_no);
ALTER TABLE hazir_tablo.su_kaydi ADD PRIMARY KEY (bolge_no, kaynak), ADD CHECK (kayit > 0), ADD CHECK ((yas = 'yok') = (kayit IS NULL)), ADD CHECK ((yas IN ('yok', 'tarihsiz')) = (son IS NULL));

-- Çelişki: son beş yılda, 100 metre içinde, bir yıl arayla iki ayrı kurumdan biri "su var" öteki "su yok" yazmış.
CREATE TABLE hazir_tablo.su_celiski AS
WITH n AS MATERIALIZED (SELECT DISTINCT ON (kaynak, ulke, nokta) kaynak, ulke, nokta, kurum, durum, tarih, bolge_no, konum FROM temiz.su_kaydi, temiz.ayar
  WHERE durum <> 'bilinmiyor' AND bolge_no IS NOT NULL AND tarih >= olcu_gunu - make_interval(years => su_eski_yil) ORDER BY kaynak, ulke, nokta, tarih DESC)
SELECT a.bolge_no, count(*) cift, min(a.kurum || ' ile ' || b.kurum) kurumlar FROM n a JOIN n b ON a.ulke = b.ulke AND a.kurum < b.kurum AND a.durum <> b.durum AND abs(a.tarih - b.tarih) <= 365 AND ST_DWithin(a.konum, b.konum, 0.00095) AND ST_DWithin(a.konum::geography, b.konum::geography, 100)
GROUP BY a.bolge_no;

-- Komşu ülkenin izlediği ama konumu bu bölgeye düşen kuyular. Bölgenin su yaşını değiştirmez, yalnız not olur.
CREATE TABLE hazir_tablo.sinir_kuyusu AS
SELECT p.bolge_no, u.ad ulke, s.kaynak, count(DISTINCT s.nokta) kuyu, max(s.tarih) son FROM temiz.su_kaydi s JOIN temiz.bolge_parca p ON p.ulke <> s.ulke AND ST_Intersects(p.geom, s.konum) JOIN temiz.ulke u ON u.kod = s.ulke
WHERE s.kaynak IN (SELECT kaynak FROM temiz.izleme_kaynagi) AND s.bolge_no IS NULL GROUP BY 1, 2, 3;

-- ---- fiyatın yaşı: taze, eski ve yok sınırlarının başladığı aylar (tek satır, ayardan) ----
CREATE TABLE hazir_tablo.ay_siniri AS
SELECT m::date bu_ay, (m - make_interval(months => fiyat_guncel_ay))::date guncel, (m - make_interval(months => fiyat_ay))::date taze, (m - make_interval(months => fiyat_yok_ay))::date gecerli, (m - make_interval(months => kuraklik_ay))::date kuraklik
FROM temiz.ayar, date_trunc('month', olcu_gunu::timestamp) m;
CREATE FUNCTION hazir_tablo.kac_ay(eski date, yeni date) RETURNS int LANGUAGE sql IMMUTABLE AS $$ SELECT ((extract(year FROM yeni) - extract(year FROM eski)) * 12 + extract(month FROM yeni) - extract(month FROM eski))::int $$;

-- ---- fiyat: bölgenin ortasına en yakın pazar. Sıra: güncel olan, temel ürünün sırası, izni açık olan, yakın olan. Yalnız perakende ve kilogram. ----
-- fiyat_yok_ay'dan eski fiyat hiç seçilmez. Bölgede yalnız öylesi varsa fiyat boş kalır, son fiyatın ayı ve pazarı son_* sütunlarına yazılır.
CREATE TABLE hazir_tablo.bolge_fiyat AS
WITH a AS (SELECT * FROM temiz.ayar, hazir_tablo.ay_siniri),
f AS MATERIALIZED (   -- pazar ve ürün başına en yeni ay. Aynı ayda iki satış birimi varsa geçen yılı bilinen, sonra büyük birim seçilir
  SELECT DISTINCT ON (k.pazar_no, e.grup) p.ulke, k.pazar_no, p.ad pazar, p.konum::geography yer, e.grup, t.sira, k.kaynak, k.kurum, k.izin, k.ay, k.fiyat, k.para, k.degisim, k.ay >= a.guncel guncel, k.ay >= a.taze taze, k.ay >= a.gecerli gecerli
  FROM temiz.fiyat_kiyas k JOIN temiz.urun_esi e USING (kaynak, urun) JOIN temiz.pazar p USING (pazar_no) JOIN temiz.temel_urun t ON (t.ulke, t.grup) = (p.ulke, e.grup), a
  WHERE k.tur = 'perakende' AND k.birim = 'kg' AND p.konum IS NOT NULL ORDER BY k.pazar_no, e.grup, k.ay DESC, k.degisim IS NULL, k.satis_birimi),
b AS (SELECT bolge_no, ulke, ST_PointOnSurface(geom)::geography orta FROM temiz.bolge)
SELECT b.bolge_no, s.*, hazir_tablo.kac_ay(s.ay, a.bu_ay) yas_ay, y.pazar en_yakin_pazar, y.km en_yakin_km, z.kurum_sayisi, c.neden celiski,
  CASE WHEN s.pazar_no IS NULL THEN e.ay END son_ay, CASE WHEN s.pazar_no IS NULL THEN e.pazar END son_pazar, CASE WHEN s.pazar_no IS NULL THEN e.km END son_km, u.pazar_notu
FROM b CROSS JOIN a JOIN temiz.ulke u ON u.kod = b.ulke
LEFT JOIN LATERAL (SELECT f.pazar_no, f.pazar, f.grup, f.kaynak, f.kurum, f.izin, f.ay, f.fiyat, f.para, f.degisim, f.guncel, f.taze, f.yer, ST_Distance(f.yer, b.orta) / 1000 km FROM f WHERE f.ulke = b.ulke AND f.gecerli AND ST_DWithin(f.yer, b.orta, a.pazar_km * 1000)
  ORDER BY f.guncel DESC, CASE WHEN NOT f.guncel THEN f.ay END DESC, f.sira, f.izin, ST_Distance(f.yer, b.orta), f.pazar_no LIMIT 1) s ON true
LEFT JOIN LATERAL (SELECT f.pazar, ST_Distance(f.yer, b.orta) / 1000 km FROM f WHERE f.ulke = b.ulke AND f.gecerli ORDER BY ST_Distance(f.yer, b.orta), f.pazar_no LIMIT 1) y ON true
LEFT JOIN LATERAL (SELECT f.pazar, f.ay, ST_Distance(f.yer, b.orta) / 1000 km FROM f WHERE f.ulke = b.ulke AND NOT f.gecerli AND ST_DWithin(f.yer, b.orta, a.pazar_km * 1000) ORDER BY f.ay DESC, ST_Distance(f.yer, b.orta), f.pazar_no LIMIT 1) e ON true
LEFT JOIN LATERAL (SELECT count(DISTINCT f.kurum) kurum_sayisi FROM f WHERE f.ulke = b.ulke AND f.gecerli AND f.grup = s.grup AND f.taze = s.taze AND ST_DWithin(f.yer, b.orta, a.pazar_km * 1000)) z ON true
LEFT JOIN LATERAL (SELECT format('%s ve %s aynı ay aynı pazarda ayrı: kilosu %s ile %s, yıllık değişim yüzde %s ile %s', s.kaynak, k.kurum, round(s.fiyat::numeric, 1), round(k.fiyat::numeric, 1), coalesce(s.degisim::text, 'bilinmiyor'), coalesce(k.degisim::text, 'bilinmiyor')) neden
  FROM temiz.fiyat_kiyas k JOIN temiz.urun_esi e USING (kaynak, urun) JOIN temiz.pazar p USING (pazar_no)
  WHERE s.taze AND k.kaynak <> s.kaynak AND e.grup = s.grup AND k.tur = 'perakende' AND k.para = s.para AND k.ay = s.ay AND ST_DWithin(p.konum::geography, s.yer, a.ayri_yer_km * 1000)
    AND (greatest(k.fiyat / s.fiyat, s.fiyat / k.fiyat) >= a.celiski_kat OR abs(k.degisim - s.degisim) >= a.celiski_puan) ORDER BY k.pazar_no LIMIT 1) c ON true;
ALTER TABLE hazir_tablo.bolge_fiyat DROP COLUMN yer, ADD PRIMARY KEY (bolge_no), ADD CHECK (son_ay IS NULL OR fiyat IS NULL);

-- Pazarların bütün ürünleri ay ay. Yok sınırından eski ay yazılmaz. Serinin tamamı eskiyse tek satır kalır: fiyat ve ay boş, son fiyatın ayı ayrı sütunda.
CREATE TABLE hazir_tablo.pazar_fiyati AS
WITH k AS (SELECT f.*, max(ay) OVER (PARTITION BY pazar_no, urun, mense, tur, para, satis_birimi, kurum) son FROM temiz.fiyat_kiyas f)
SELECT p.ulke, k.pazar_no, p.ad pazar, p.bolge_no, k.kaynak, k.kurum, k.urun, e.grup, k.mense, k.tur, k.para, k.satis_birimi, k.birim,
  (CASE WHEN k.ay >= a.taze THEN 'taze' WHEN k.ay >= a.gecerli THEN 'eski' ELSE 'yok' END)::hazir_tablo.hal hal, k.ay = k.son en_yeni, CASE WHEN k.ay >= a.gecerli THEN k.ay END ay, CASE WHEN k.ay >= a.gecerli THEN k.fiyat END fiyat,
  CASE WHEN k.ay >= a.gecerli THEN k.gecen_yil END gecen_yil, CASE WHEN k.ay >= a.gecerli THEN k.degisim END degisim, k.son son_ay, k.izin
FROM k CROSS JOIN hazir_tablo.ay_siniri a JOIN temiz.pazar p USING (pazar_no) LEFT JOIN temiz.urun_esi e ON (e.kaynak, e.urun) = (k.kaynak, k.urun) WHERE k.ay >= a.gecerli OR k.ay = k.son;
ALTER TABLE hazir_tablo.pazar_fiyati ADD CHECK (fiyat > 0), ADD CHECK ((hal = 'yok') = (fiyat IS NULL)), ADD CHECK ((ay IS NULL) = (fiyat IS NULL));
CREATE INDEX ON hazir_tablo.pazar_fiyati (ulke, pazar, ay);

-- ---- bölge özeti: bölge başına bir satır ----
CREATE TABLE hazir_tablo.bolge_ozet AS
WITH g AS (SELECT DISTINCT ON (birim_no) * FROM temiz.aclik WHERE tur = 'gözlem' AND NOT kamp ORDER BY birim_no, rapor_ayi DESC, yardim_dahil),
t AS (SELECT DISTINCT ON (birim_no) a.* FROM temiz.aclik a, temiz.ayar WHERE tur <> 'gözlem' AND NOT kamp AND olcu_gunu BETWEEN baslangic AND bitis ORDER BY birim_no, rapor_ayi DESC, tur, yardim_dahil),   -- bugünü kapsayan en yeni tahmin
s AS (SELECT bolge_no, sum(nokta - ortak) nokta, sum(kayit)::bigint kayit, max(son) son, max(son_toplusuz) son_toplusuz, sum(kayit - toplu)::bigint kayit_toplusuz, max(son) FILTER (WHERE izin = 'açık') son_acik, sum(kayit) FILTER (WHERE izin = 'açık')::bigint kayit_acik, max(izin) izin FROM hazir_tablo.su_kaydi GROUP BY 1),
o AS (SELECT bolge_no, nullif(count(DISTINCT kurum), 0) kurum FROM temiz.su_kaydi WHERE bolge_no IS NOT NULL GROUP BY 1),
i AS (SELECT DISTINCT ON (hedef) * FROM temiz.iklim_hedef WHERE tur = 'bölge' AND spei3 IS NOT NULL ORDER BY hedef, ay DESC)
SELECT b.bolge_no, b.ulke, g.duzey aclik_duzeyi, g.rapor_ayi aclik_tarihi, g.baslangic aclik_bas, g.bitis aclik_bit, g.yardim_dahil, t.duzey tahmin_duzeyi, t.baslangic tahmin_bas, t.bitis tahmin_bit,
  hazir_tablo.yas(s.kayit, s.son) su_yasi, s.son su_son, s.nokta su_nokta, o.kurum su_kurum, hazir_tablo.yas(s.kayit_toplusuz, s.son_toplusuz) su_yasi_toplusuz, hazir_tablo.yas(s.kayit_acik, s.son_acik) su_yasi_acik, s.son_acik su_son_acik, s.izin su_izin,
  (SELECT string_agg(format('Sınıra yakın yerde %s izlemesinin %s kuyusu var', k.ulke, k.kuyu), '. ') FROM hazir_tablo.sinir_kuyusu k WHERE k.bolge_no = b.bolge_no) sinir_notu,
  f.grup fiyat_urun, f.fiyat, f.para fiyat_para, f.ay fiyat_ay, f.degisim fiyat_degisim, f.pazar, f.km pazar_km, f.kaynak fiyat_kaynagi, f.kurum fiyat_kurumu, f.izin fiyat_izin,
  i.spei3, i.spei12, i.ay iklim_ay, i.pay iklim_pay, i.ilce_sayisi iklim_ilce, n.nufus, n.yil nufus_yili, n.guvensiz nufus_guvensiz
FROM temiz.bolge b LEFT JOIN g ON g.birim_no = b.bolge_no LEFT JOIN t ON t.birim_no = b.bolge_no LEFT JOIN s USING (bolge_no) LEFT JOIN o USING (bolge_no) LEFT JOIN hazir_tablo.bolge_fiyat f USING (bolge_no) LEFT JOIN i ON i.hedef = b.bolge_no LEFT JOIN temiz.nufus n USING (bolge_no);
ALTER TABLE hazir_tablo.bolge_ozet ADD PRIMARY KEY (bolge_no), ALTER aclik_duzeyi SET NOT NULL, ADD CHECK (su_nokta > 0), ADD CHECK ((su_yasi = 'yok') = (su_nokta IS NULL)), ADD CHECK (fiyat > 0);

-- ---- değerin bölgeye nasıl taşındığı ----
CREATE TABLE hazir_tablo.aktarma AS
SELECT bolge_no, ulke, 'açlık'::hazir_tablo.konu konu, 'doğrudan: bölgenin kendi değeri' yontem, NULL::numeric uzaklik_km, NULL::numeric ortusme FROM temiz.bolge UNION ALL
SELECT bolge_no, ulke, 'su', 'doğrudan: bölgenin içine düşen noktalar', NULL, NULL FROM temiz.bolge UNION ALL
SELECT bolge_no, ulke, 'fiyat', 'en yakın pazar: ' || pazar, round(pazar_km::numeric), NULL FROM hazir_tablo.bolge_ozet WHERE pazar IS NOT NULL UNION ALL
SELECT bolge_no, ulke, 'kuraklık', format('alan payıyla ortalama, %s ilçeden', iklim_ilce), NULL, round(least(100 * iklim_pay, 100)::numeric) FROM hazir_tablo.bolge_ozet WHERE iklim_pay IS NOT NULL;

-- ---- veri durumu: bölge x dört konu ----
CREATE TABLE hazir_tablo.veri_durumu (bolge_no text NOT NULL REFERENCES temiz.bolge, konu hazir_tablo.konu NOT NULL, hal hazir_tablo.hal NOT NULL, neden text NOT NULL, tarih date, kurum_sayisi int CHECK (kurum_sayisi > 0), izin temiz.izin NOT NULL, son_bilinen date,
  PRIMARY KEY (bolge_no, konu), CHECK (hal <> 'yok' OR (tarih IS NULL AND kurum_sayisi IS NULL)), CHECK (son_bilinen IS NULL OR hal = 'yok'));   -- son_bilinen: çok eski olduğu için yok sayılan değerin tarihi
-- Açlık: ülkenin en yeni gözlemi taze sayılır (ayar: aclik_en_yeni). Gözlem ayı ve bugünü neyin kapsadığı her satırda yazar.
INSERT INTO hazir_tablo.veri_durumu
SELECT bolge_no, 'açlık', (CASE WHEN aclik_en_yeni AND aclik_tarihi = max(aclik_tarihi) OVER (PARTITION BY ulke) OR olcu_gunu BETWEEN aclik_bas AND aclik_bit OR tahmin_duzeyi IS NOT NULL THEN 'taze' ELSE 'eski' END)::hazir_tablo.hal,
  format('Son gözlem %s', to_char(aclik_tarihi, 'YYYY-MM')) || CASE WHEN olcu_gunu BETWEEN aclik_bas AND aclik_bit THEN ', bugünü kapsıyor' WHEN tahmin_duzeyi IS NOT NULL THEN format('. Bugünü gözlem değil, %s ile %s arası için yapılmış tahmin kapsıyor', tahmin_bas, tahmin_bit) ELSE ', bugünü kapsayan tahmin de yok' END
  || CASE WHEN yardim_dahil THEN '. Düzey dağıtılan yardım hesaba katılarak verilmiş' ELSE '' END, aclik_tarihi, 1, 'açık' FROM hazir_tablo.bolge_ozet, temiz.ayar;
INSERT INTO hazir_tablo.veri_durumu
SELECT o.bolge_no, 'su', (CASE WHEN su_yasi = 'yok' THEN 'yok' WHEN c.cift IS NOT NULL THEN 'çelişkili' WHEN su_yasi = '0-3 yıl' THEN 'taze' ELSE 'eski' END)::hazir_tablo.hal,
  CASE WHEN su_yasi = 'yok' THEN 'Su noktası kaydı yok. Bu, orada su yok demek değildir' WHEN su_yasi = 'tarihsiz' THEN 'Kayıt var ama tarihi bilinmiyor, güncel sayılmaz' ELSE format('En yeni kayıt %s', su_son) || CASE su_yasi WHEN '0-3 yıl' THEN ', son 3 yıl içinde' WHEN '3-5 yıl' THEN ', 3-5 yıllık' ELSE ', 5 yıldan eski' END END
  || CASE WHEN c.cift IS NOT NULL THEN format('. Aynı yer için %s bir yıl içinde biri su var öteki su yok yazmış (%s yer)', c.kurumlar, c.cift) ELSE '' END
  || CASE WHEN su_yasi = '0-3 yıl' AND su_yasi_toplusuz <> '0-3 yıl' THEN '. Tazeliği yalnız toplu değiştirilmiş kayıtlardan geliyor' ELSE '' END || coalesce('. ' || sinir_notu, ''),
  su_son, su_kurum, coalesce(su_izin, 'açık') FROM hazir_tablo.bolge_ozet o LEFT JOIN hazir_tablo.su_celiski c USING (bolge_no);
INSERT INTO hazir_tablo.veri_durumu
SELECT bolge_no, 'fiyat', (CASE WHEN pazar IS NULL THEN 'yok' WHEN celiski IS NOT NULL THEN 'çelişkili' WHEN taze THEN 'taze' ELSE 'eski' END)::hazir_tablo.hal,
  CASE WHEN pazar IS NULL THEN CASE WHEN son_ay IS NOT NULL THEN format('%s km içindeki son temel tahıl fiyatı %s ayından (%s pazarı, %s km), %s aydan eski olduğu için yok sayıldı', a.pazar_km, to_char(son_ay, 'YYYY-MM'), son_pazar, round(son_km), a.fiyat_yok_ay) ELSE format('%s km içinde temel tahıl fiyatı olan pazar yok', a.pazar_km) END
      || CASE WHEN en_yakin_pazar IS NOT NULL THEN format('. Sınırın dışındaki en yakın pazar %s (%s km)', en_yakin_pazar, ceil(en_yakin_km)) ELSE '' END
    ELSE coalesce(celiski, format('%s pazarının %s fiyatı, %s km uzakta', pazar, to_char(ay, 'YYYY-MM'), round(km))) || CASE WHEN NOT taze THEN format('. %s aylık fiyat, %s aydan eski', yas_ay, a.fiyat_ay) WHEN NOT guncel THEN format('. %s aylık fiyat', yas_ay) ELSE '' END
      || CASE WHEN degisim IS NULL THEN '. Geçen yılın aynı ayı yok, kıyaslanamaz' ELSE '' END END || coalesce('. ' || pazar_notu, ''),
  ay, CASE WHEN pazar IS NOT NULL THEN kurum_sayisi END, coalesce(izin, 'açık'), son_ay FROM hazir_tablo.bolge_fiyat, temiz.ayar a;
INSERT INTO hazir_tablo.veri_durumu
SELECT bolge_no, 'kuraklık', (CASE WHEN spei3 IS NULL THEN 'yok' WHEN iklim_ay >= date_trunc('month', olcu_gunu) - make_interval(months => kuraklik_ay) THEN 'taze' ELSE 'eski' END)::hazir_tablo.hal,
  CASE WHEN spei3 IS NULL THEN 'Bölgenin yarısından azı iklim ilçeleriyle örtüşüyor' ELSE format('%s ayında biten üç ayın değeri', to_char(iklim_ay, 'YYYY-MM')) END, CASE WHEN spei3 IS NOT NULL THEN iklim_ay END, CASE WHEN spei3 IS NOT NULL THEN 1 END, 'açık' FROM hazir_tablo.bolge_ozet, temiz.ayar;

-- ---- kuyu başı su fiyatı: aynı kuyunun iki çeyreği kıyaslanır, il değeri kuyuların kendi değişimlerinin ortancasıdır. Kaydı olmayan ülke tek satırla "yok" yazılır ----
CREATE TABLE hazir_tablo.su_fiyati AS
WITH q AS (SELECT ulke, kuyu, bolge_adi, izin, date_trunc('quarter', tarih)::date c, percentile_cont(0.5) WITHIN GROUP (ORDER BY fiyat_usd_200l) f FROM temiz.kuyu_fiyati WHERE fiyat_usd_200l IS NOT NULL GROUP BY 1, 2, 3, 4, 5),
k AS (SELECT q.*, o.f onceki, y.f gecen_yil FROM q LEFT JOIN q o ON (o.ulke, o.kuyu) = (q.ulke, q.kuyu) AND o.c = (q.c - interval '3 months')::date LEFT JOIN q y ON (y.ulke, y.kuyu) = (q.ulke, q.kuyu) AND y.c = (q.c - interval '1 year')::date),
t AS (SELECT ulke, bolge_adi, c, izin, count(*) kuyu, percentile_cont(0.5) WITHIN GROUP (ORDER BY f) fiyat, nullif(count(onceki), 0) kiyaslanan, CASE WHEN count(onceki) > 0 THEN count(*) FILTER (WHERE f > onceki) END artan, CASE WHEN count(onceki) > 0 THEN count(*) FILTER (WHERE f < onceki) END azalan,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY 100 * (f / onceki - 1)) degisim, percentile_cont(0.5) WITHIN GROUP (ORDER BY 100 * (f / gecen_yil - 1)) yillik, max(c) OVER (PARTITION BY ulke, bolge_adi) son FROM k GROUP BY 1, 2, 3, 4)
SELECT t.ulke, coalesce(i.il, t.bolge_adi) il, (CASE WHEN g.ay >= a.taze THEN 'taze' WHEN g.ay >= a.gecerli THEN 'eski' ELSE 'yok' END)::hazir_tablo.hal hal, CASE WHEN g.ay >= a.gecerli THEN t.c END ceyrek, t.izin,
  CASE WHEN g.ay >= a.gecerli THEN t.kuyu END kuyu, CASE WHEN g.ay >= a.gecerli THEN t.fiyat END fiyat, CASE WHEN g.ay >= a.gecerli THEN t.kiyaslanan END kiyaslanan, CASE WHEN g.ay >= a.gecerli THEN t.artan END artan, CASE WHEN g.ay >= a.gecerli THEN t.azalan END azalan,
  CASE WHEN g.ay >= a.gecerli THEN t.degisim END degisim, CASE WHEN g.ay >= a.gecerli THEN t.yillik END yillik,
  CASE WHEN g.ay >= a.gecerli THEN 'İzlenen sondaj kuyularının kuyu başı fiyatı. Kuyunun kırda mı kentte mi olduğu yazmıyor' ELSE format('Son fiyat %s çeyreğinden, çok eski olduğu için yok sayıldı', to_char(t.c, 'YYYY "Ç"Q')) END neden
FROM t CROSS JOIN hazir_tablo.ay_siniri a CROSS JOIN LATERAL (SELECT (t.c + interval '2 months')::date ay) g LEFT JOIN temiz.il_esi i ON (i.ulke, i.kaynaktaki_ad) = (t.ulke, t.bolge_adi) WHERE g.ay >= a.gecerli OR t.c = t.son
UNION ALL SELECT kod, NULL, 'yok', NULL, 'açık', NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'Bu ülke için kuyu başı su fiyatı kaydımız yok. Bu, suyun ücretsiz olduğu anlamına gelmez' FROM temiz.ulke u WHERE NOT EXISTS (SELECT 1 FROM t WHERE t.ulke = u.kod);
ALTER TABLE hazir_tablo.su_fiyati ADD CHECK (fiyat > 0), ADD CHECK (kuyu > 0), ADD CHECK ((hal = 'yok') = (fiyat IS NULL)), ADD UNIQUE NULLS NOT DISTINCT (ulke, il, ceyrek);

-- ---- kaynak durumu: ülke x kaynak. Ülkenin tamamı sayılır, bölgeye düşmeyen kayıt da içindedir. Olmayan ya da kullanılmayan kaynak "yok" ve nedeniyle yazılır ----
CREATE TABLE hazir_tablo.kaynak_durumu AS
WITH a AS (SELECT * FROM temiz.ayar, hazir_tablo.ay_siniri),
s AS (
  SELECT ulke, 'su' konu, kaynak, count(*) kayit, min(tarih) ilk, max(tarih) son, count(*) FILTER (WHERE tarih IS NULL) tarihsiz, count(*) FILTER (WHERE bolge_no IS NULL) disarida, count(*) FILTER (WHERE durum IN ('su var', 'su yok')) durumu_yazan, max(izin) izin FROM temiz.su_kaydi GROUP BY 1, 3 UNION ALL
  SELECT ulke, 'açlık', 'FEWS NET', count(*), min(rapor_ayi), max(rapor_ayi), NULL, NULL, NULL, max(izin) FROM temiz.aclik WHERE tur = 'gözlem' AND NOT kamp GROUP BY 1 UNION ALL
  SELECT ulke, 'açlık', 'IPC', count(*), min(analiz), max(analiz), NULL, NULL, NULL, max(izin) FROM temiz.ipc GROUP BY 1 UNION ALL
  SELECT p.ulke, 'fiyat', f.kaynak, count(*), min(f.ay), max(f.ay), NULL, NULL, NULL, max(f.izin) FROM temiz.fiyat f JOIN temiz.pazar p USING (pazar_no) WHERE f.supheli IS NULL GROUP BY 1, 3 UNION ALL
  SELECT ulke, 'su fiyatı', kaynak, count(*), min(tarih), max(tarih), NULL, NULL, NULL, max(izin) FROM temiz.kuyu_fiyati WHERE fiyat_usd_200l IS NOT NULL GROUP BY 1, 3 UNION ALL
  SELECT ulke, 'kuraklık', 'Kağıttaki Orman iklim', count(*), min(ay), max(ay), NULL, NULL, NULL, 'açık' FROM temiz.iklim WHERE spei3 IS NOT NULL GROUP BY 1),
e(tablo, konu, kaynak) AS (VALUES ('wpdx', 'su', 'WPdx'), ('grid3', 'su', 'GRID3'),
  ('fews_aclik', 'açlık', 'FEWS NET'), ('ipc', 'açlık', 'IPC'), ('wfp', 'fiyat', 'WFP'), ('fews_fiyat', 'fiyat', 'FEWS NET'), ('iklim', 'kuraklık', 'Kağıttaki Orman iklim') UNION ALL SELECT tablo, konu, kaynak FROM temiz.ek_kaynak),
i AS (SELECT ulke, tablo, max(indirme_zamani)::date gun FROM ham.dosya GROUP BY 1, 2)
SELECT u.kod ulke, e.konu, e.kaynak,
  (CASE WHEN s.kayit IS NULL THEN 'yok' WHEN e.tablo = 'fews_aclik' AND a.aclik_en_yeni THEN 'taze' WHEN e.tablo = 'ipc' THEN CASE WHEN (SELECT max(bitis) FROM temiz.ipc WHERE ulke = u.kod) >= a.olcu_gunu THEN 'taze' ELSE 'eski' END WHEN s.son >= CASE e.konu WHEN 'su' THEN a.olcu_gunu - make_interval(years => a.su_yil) WHEN 'kuraklık' THEN a.kuraklik ELSE a.taze END THEN 'taze' ELSE 'eski' END)::hazir_tablo.hal hal,
  s.kayit, s.ilk, s.son, nullif(s.tarihsiz, 0) tarihsiz, nullif(s.disarida, 0) disarida, CASE WHEN e.konu = 'su' AND s.kayit IS NOT NULL THEN s.durumu_yazan END durumu_yazan, i.gun indirme, coalesce(s.izin, 'açık') izin,
  CASE WHEN s.kayit IS NULL THEN coalesce('Kullanılmıyor: ' || (u.kullanma ->> e.tablo), u.yok ->> e.tablo, 'Bu ülke için kayıt gelmedi') WHEN e.konu = 'su' AND s.durumu_yazan = 0 THEN 'Suyun olup olmadığını hiç yazmıyor, yalnız kaydın tarihi var' WHEN e.konu = 'açlık' THEN 'Düzeyi yazar, nedenini yazmaz' ELSE 'Kullanılıyor' END neden
FROM temiz.ulke u CROSS JOIN e CROSS JOIN a LEFT JOIN i ON (i.ulke, i.tablo) = (u.kod, e.tablo) LEFT JOIN s ON (s.ulke, s.konu, s.kaynak) = (u.kod, e.konu, e.kaynak) WHERE s.kayit IS NOT NULL OR i.gun IS NOT NULL OR u.yok ? e.tablo OR u.kullanma ? e.tablo;
ALTER TABLE hazir_tablo.kaynak_durumu ADD PRIMARY KEY (ulke, konu, kaynak), ADD CHECK (kayit > 0);

ANALYZE;
