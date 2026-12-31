-- Fiyat: WFP ve FEWS NET. Birim kilograma (sıvıda litreye) çevrilir, çevrilemeyen birim atılır, tanınmayan birim hatadır.
-- Perakende ve toptan ayrı satırda. "kullanma" kararı verilmiş kaynak ülke ayarında yazar, hiç alınmaz.
CREATE TABLE temiz.birim AS SELECT unit ham, (temiz.birim_coz(unit, a.atilan_birim)).* FROM (SELECT unit FROM ham.wfp UNION SELECT unit FROM ham.fews_fiyat) b, temiz.ayar a WHERE unit IS NOT NULL;

CREATE TEMP TABLE f ON COMMIT DROP AS
SELECT 'WFP' kaynak, h.ulke, 'WFP:' || market_id pazar_no, market pazar, longitude::temiz.sayi x, latitude::temiz.sayi y, 'WFP' kurum, h.izin::temiz.izin izin, commodity urun, 'yerel ya da ithal' mense,
  temiz.cevir(pricetype, '{"Retail": "perakende", "Wholesale": "toptan"}', 'WFP fiyat türü')::temiz.fiyat_turu tur, currency para, unit satis_birimi, date_trunc('month', date::date)::date ay, price::temiz.sayi fiyat, NULL::temiz.sayi kaynagin_fiyati
FROM ham.wfp h JOIN temiz.ulke u ON u.kod = h.ulke WHERE NOT u.kullanma ? 'wfp'
UNION ALL
SELECT 'FEWS NET', h.ulke, 'FEWS:' || market_id::numeric::int, market, longitude::temiz.sayi, latitude::temiz.sayi, source_organization, h.izin::temiz.izin, product, temiz.cevir(product_source, '{"Local": "yerel", "Import": "ithal", "Export": "ihraç"}', 'FEWS NET menşei'),
  temiz.cevir(price_type, '{"Retail": "perakende", "Wholesale": "toptan"}', 'FEWS NET fiyat türü')::temiz.fiyat_turu, currency, unit, date_trunc('month', period_date::date)::date, value::temiz.sayi, common_unit_price::temiz.sayi
FROM ham.fews_fiyat h, temiz.ayar a WHERE price_type NOT IN ('Wage', 'Export') AND source_document NOT LIKE a.atilan_belge;

INSERT INTO temiz.pazar SELECT DISTINCT ON (pazar_no) pazar_no, kaynak, ulke, pazar, ST_SetSRID(ST_MakePoint(x, y), 4326), temiz.bolge_bul(ST_SetSRID(ST_MakePoint(x, y), 4326), ulke) FROM f ORDER BY pazar_no, ay DESC;
INSERT INTO temiz.fiyat SELECT pazar_no, kaynak, kurum, izin, urun, mense, tur, para, satis_birimi, b.birim, ay, fiyat / b.kat,
  CASE WHEN abs(fiyat / b.kat / kaynagin_fiyati - 1) > 0.01 THEN 'birim, kaynağın kendi kilogram fiyatıyla çelişiyor' END FROM f JOIN temiz.birim b ON b.ham = f.satis_birimi WHERE b.birim IS NOT NULL AND fiyat IS NOT NULL;
ANALYZE temiz.fiyat; ANALYZE temiz.pazar;
-- Birim hatası: aynı kaynak, ülke, ürün, tür ve ayda ortancadan supheli_kat kat ayrı fiyat (en az 5 pazar varsa). Silinmez, işaretlenir ve hazır katmana geçmez.
WITH o AS (SELECT f.kaynak, p.ulke, f.urun, f.mense, f.tur, f.para, f.birim, f.ay, percentile_cont(0.5) WITHIN GROUP (ORDER BY f.fiyat) orta FROM temiz.fiyat f JOIN temiz.pazar p USING (pazar_no) GROUP BY 1, 2, 3, 4, 5, 6, 7, 8 HAVING count(DISTINCT pazar_no) >= 5)
UPDATE temiz.fiyat f SET supheli = 'aynı ayın ülke ortancasından ' || CASE WHEN f.fiyat > o.orta THEN 'çok yüksek' ELSE 'çok düşük' END || ', birim hatası olabilir'
FROM o, temiz.pazar p, temiz.ayar a WHERE p.pazar_no = f.pazar_no AND (o.kaynak, o.ulke, o.urun, o.mense, o.tur, o.para, o.birim, o.ay) = (f.kaynak, p.ulke, f.urun, f.mense, f.tur, f.para, f.birim, f.ay)
  AND f.supheli IS NULL AND (f.fiyat > o.orta * a.supheli_kat OR f.fiyat < o.orta / a.supheli_kat);

-- Geçen yılın aynı ayıyla kıyas: aynı pazar, ürün, menşe, fiyat türü, para, satış birimi ve derleyen kurum. Geçen yılın değeri yoksa kıyas boş kalır.
CREATE TABLE temiz.fiyat_kiyas AS
SELECT f.*, g.fiyat gecen_yil, round((100 * (f.fiyat / g.fiyat - 1))::numeric, 1) degisim
FROM temiz.fiyat f LEFT JOIN temiz.fiyat g ON (g.pazar_no, g.urun, g.mense, g.tur, g.para, g.satis_birimi, g.kurum) = (f.pazar_no, f.urun, f.mense, f.tur, f.para, f.satis_birimi, f.kurum) AND g.ay = (f.ay - interval '1 year')::date AND g.supheli IS NULL
WHERE f.supheli IS NULL;
CREATE INDEX ON temiz.fiyat_kiyas (pazar_no, urun, ay);
