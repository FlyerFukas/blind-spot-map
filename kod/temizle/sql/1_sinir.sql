-- Ülke, ilçe ve FEWS NET bölgesi. Bozuk çokgen okunurken onarılır.
UPDATE temiz.ulke u SET geom = (SELECT ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_Union(ST_MakeValid(o.geom))), 3)) FROM ham.ocha o WHERE o.ulke = u.kod AND o.duzey = '0');
INSERT INTO temiz.ilce SELECT adm2_pcode, ulke, adm1_name, adm2_name, ST_Multi(ST_CollectionExtract(ST_MakeValid(geom), 3)) FROM ham.ocha WHERE duzey = '2';

-- En yeni gözlemin bölgeleri. Kamp nokta olarak gelir, bölge değildir. 88, 99 ve boş "düzey yok" demek, bölge sayımına girmez.
-- Tam ad "kuşak, ilçe, varsa ara birim, il, ülke" sırasında. Ara birim atılırsa Kenya'da aynı adı taşıyan ayrı bölgeler çıkar. Kuşak adında da virgül olabildiği için önce kuşak adı baştan kesilir.
INSERT INTO temiz.bolge
WITH son AS (SELECT ulke, max(reporting_date) t FROM ham.fews_bolge WHERE scenario = 'CS' AND unit_type LIKE 'fsc%' GROUP BY ulke),
b AS (
  SELECT DISTINCT ON (fnid) fnid, h.ulke, unit_type, geographic_unit_name ad, geom,
    CASE WHEN starts_with(geographic_unit_full_name, geographic_unit_name || ', ') THEN string_to_array(substr(geographic_unit_full_name, length(geographic_unit_name) + 3), ', ') END p
  FROM ham.fews_bolge h JOIN son ON son.ulke = h.ulke AND son.t = h.reporting_date
  WHERE scenario = 'CS' AND unit_type LIKE 'fsc%' AND value::numeric IN (1, 2, 3, 4, 5) ORDER BY fnid),
k AS (SELECT *, cardinality(p) - 1 n, unit_type = 'fsc_admin' yalniz_idari FROM b),   -- son parça ülke adı
a AS (SELECT *, p[n] il, CASE WHEN yalniz_idari THEN ad WHEN n >= 2 THEN p[1] END ilce, CASE WHEN yalniz_idari AND n >= 2 THEN p[1] WHEN n >= 3 THEN p[2] END ara, CASE WHEN NOT yalniz_idari THEN ad END kusak FROM k)
SELECT fnid, ulke, concat_ws(', ', ilce, ara, il) || coalesce(' (' || kusak || ')', ''), il, ara, ilce, kusak, ST_Multi(ST_CollectionExtract(ST_MakeValid(geom), 3))
FROM a WHERE (SELECT coalesce(il, a.il) FROM temiz.ayar) = a.il;
CREATE INDEX ON temiz.bolge USING gist (geom);
CREATE INDEX ON temiz.ilce USING gist (geom);

-- Büyük çokgenler küçük parçalara bölünür, nokta araması hızlanır.
CREATE TABLE temiz.bolge_parca AS SELECT bolge_no, ulke, ST_Subdivide(geom, 100) geom FROM temiz.bolge;
CREATE TABLE temiz.ulke_parca AS SELECT kod ulke, ST_Subdivide(geom, 100) geom FROM temiz.ulke;
CREATE INDEX ON temiz.bolge_parca USING gist (geom);
CREATE INDEX ON temiz.ulke_parca USING gist (geom);
ANALYZE temiz.bolge_parca; ANALYZE temiz.ulke_parca;

CREATE FUNCTION temiz.bolge_bul(n geometry, u text) RETURNS text LANGUAGE sql STABLE AS
$$ SELECT bolge_no FROM temiz.bolge_parca p WHERE ST_Intersects(p.geom, n) AND p.ulke = u LIMIT 1 $$;
-- Noktanın kendi ülkesinin OCHA sınırına uzaklığı, km. İçerideyse 0.
CREATE FUNCTION temiz.sinira_km(n geometry, u text) RETURNS double precision LANGUAGE sql STABLE AS
$$ SELECT CASE WHEN EXISTS (SELECT 1 FROM temiz.ulke_parca p WHERE p.ulke = u AND ST_Intersects(p.geom, n)) THEN 0
               ELSE (SELECT ST_Distance(p.geom::geography, n::geography) / 1000 FROM temiz.ulke_parca p WHERE p.ulke = u ORDER BY p.geom <-> n LIMIT 1) END $$;
