-- İklim: aylık tabloda eksi değer kurak demek, işaret değiştirilmez. İlçe değeri bölgeye alan payıyla aktarılır.
INSERT INTO temiz.iklim
SELECT k, ulke, to_date(ay, 'YYYY-MM'), max(deger::temiz.sayi) FILTER (WHERE gosterge = 'spei3'), max(deger::temiz.sayi) FILTER (WHERE gosterge = 'spei12'), max(deger::temiz.sayi) FILTER (WHERE gosterge = 'yagis'),
  max(deger::temiz.sayi) FILTER (WHERE gosterge = 'sicaklik'), max(deger::temiz.sayi) FILTER (WHERE gosterge = 'toprak') FROM ham.iklim GROUP BY k, ulke, ay;

-- Kesişim eşit alanlı izdüşümde (6933) bir kez hesaplanır, pay saklanır.
CREATE TEMP TABLE s ON COMMIT DROP AS SELECT "shapeID" k, ulke, ST_Subdivide(ST_Transform(ST_MakeValid(geom), 6933), 200) geom FROM ham.iklim_sinir;
CREATE INDEX ON s USING gist (geom);
INSERT INTO temiz.iklim_payi
SELECT hedef, tur, k, alan / toplam FROM (
  SELECT h.no hedef, h.tur, s.k, sum(ST_Area(ST_Intersection(h.geom, s.geom))) alan, h.toplam
  FROM (SELECT bolge_no no, 'bölge' tur, ulke, ST_Subdivide(ST_MakeValid(ST_Transform(geom, 6933)), 200) geom, ST_Area(ST_Transform(geom, 6933)) toplam FROM temiz.bolge
        UNION ALL SELECT kod, 'ilçe', ulke, ST_Subdivide(ST_MakeValid(ST_Transform(geom, 6933)), 200), ST_Area(ST_Transform(geom, 6933)) FROM temiz.ilce) h
  JOIN s ON s.ulke = h.ulke AND ST_Intersects(h.geom, s.geom) GROUP BY 1, 2, 3, 5) x WHERE alan > 0;

-- Alanın yeterince büyük kısmı bilinmiyorsa değer boş kalır.
CREATE TABLE temiz.iklim_hedef AS
SELECT p.tur, p.hedef, i.ay, sum(pay) pay, count(*) ilce_sayisi, sum(pay * spei3) / sum(pay) FILTER (WHERE spei3 IS NOT NULL) spei3, sum(pay * spei12) / sum(pay) FILTER (WHERE spei12 IS NOT NULL) spei12,
  sum(pay * yagis_mm) / sum(pay) FILTER (WHERE yagis_mm IS NOT NULL) yagis_mm, sum(pay * sicaklik_c) / sum(pay) FILTER (WHERE sicaklik_c IS NOT NULL) sicaklik_c
FROM temiz.iklim_payi p JOIN temiz.iklim i ON i.ilce_no = p.ilce_no, temiz.ayar a GROUP BY p.tur, p.hedef, i.ay, a.iklim_en_az_pay HAVING sum(pay) >= a.iklim_en_az_pay;
CREATE INDEX ON temiz.iklim_hedef (tur, hedef, ay);
