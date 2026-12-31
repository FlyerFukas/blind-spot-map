-- Veri uyarıları: temizlik katmanının elediği, düzelttiği, işaretlediği ya da testin yakaladığı her kusur, yer ve kaynak başına sayılıp tek cümleyle yazılır.
-- Hiçbir değeri değiştirmez, yalnız ham ve temiz katmana bakar. Yeni kural 3_su, 4_fiyat gibi dosyalara eklenince karşılığı buraya da yazılır.
-- Kusurun yeri il düzeyindedir. bolge_no yalnız tek bir bölge etkilenmişse dolar. il boşsa kusurun yeri bilinmiyor ya da ülkenin geneline ait.
CREATE TEMP TABLE u (ulke text, il text, bolge_no text, konu text, kaynak text, donem date, tur text, satir bigint, metin text) ON COMMIT DROP;
CREATE TEMP TABLE sabit ON COMMIT DROP AS SELECT olcu_gunu, toplu_gun, atilan_belge, supheli_kat, su_fiyat_ust FROM temiz.ayar;   -- ayarın "il" sütunu olmadan
CREATE FUNCTION hazir_tablo.pay(n bigint, toplam bigint) RETURNS text LANGUAGE sql IMMUTABLE AS $$ SELECT format('bu yerde aynı kaynaktan %s satırın yüzde ', toplam) || CASE WHEN n < toplam * 0.01 THEN '1''den azı' ELSE round(100.0 * n / toplam) || ' kadarı' END $$;
CREATE FUNCTION hazir_tablo.tek(b text[]) RETURNS text LANGUAGE sql IMMUTABLE AS $$ SELECT CASE WHEN count(DISTINCT x) = 1 AND count(*) = count(x) THEN min(x) END FROM unnest(b) x $$;
CREATE FUNCTION hazir_tablo.kisa(x double precision) RETURNS text LANGUAGE sql IMMUTABLE AS $$ SELECT trim_scale(round(x::numeric, CASE WHEN abs(x) < 10 THEN 2 ELSE 0 END))::text $$;

-- ---- su ----
CREATE TEMP TABLE sk ON COMMIT DROP AS SELECT s.*, b.il, a.olcu_gunu, (a.toplu_gun ->> s.kaynak)::date toplu_gun FROM temiz.su_kaydi s LEFT JOIN temiz.bolge b USING (bolge_no), sabit a;
CREATE TEMP TABLE st ON COMMIT DROP AS SELECT ulke, il, kaynak, count(*) n FROM sk GROUP BY 1, 2, 3;
ANALYZE sk;
INSERT INTO u
SELECT ulke, sk.il, hazir_tablo.tek(array_agg(DISTINCT bolge_no)), 'su', kaynak, max(tarih_ham), k.tur, count(*), format(k.metin, count(*), min(tarih_ham), max(tarih_ham)) || ' (' || hazir_tablo.pay(count(*), min(n)) || ')'
FROM sk JOIN st USING (ulke, kaynak), LATERAL (VALUES
  ('gelecek tarih', tarih_ham > olcu_gunu, '%s su kaydının tarihi ölçü gününden sonra (%s ile %s arası), bu tarih kullanılmadı ve bilinmiyor sayıldı'),
  ('toplu tarih', tarih_ham = toplu_gun, '%s su kaydının tarihi toplu aktarım günü (%s), sahaya gidilen gün olmadığı için bilinmiyor sayıldı'),
  ('olmayacak tarih', tarih_ham < '1950-01-01' OR tarih_ham = '1970-01-01', '%s su kaydının tarihi olmayacak kadar eski ya da bilgisayarın sıfır günü (%s ile %s arası), yaşına güvenilmez'),
  ('boş tarih', tarih_ham IS NULL, '%s su kaydının tarihi boş, yaşı bilinmiyor'),
  ('toplu değişiklik', toplu, '%s su kaydı aynı dakikada başka birçok kayıtla birlikte değiştirilmiş (%s ile %s arası), tarihi sahaya gidilen gün olmayabilir'),
  ('olası kopya', olasi_kopya, '%s su kaydını kaynak olası kopya diye işaretlemiş, silinmedi ve sayıya giriyor'),
  ('iki kaynakta ortak kayıt', ortak, '%s su kaydının 100 metre yakınında başka bir kaynağın kaydı da var, bölge özetinde bir kez sayıldı')) k(tur, var, metin)
WHERE k.var AND st.il IS NOT DISTINCT FROM sk.il GROUP BY ulke, sk.il, st.il, kaynak, k.tur, k.metin;

-- Tek tarihe yığılma: bir bölgenin aynı kaynaktaki kayıtlarının en az yüzde 80'i tek günden. Bilinen toplu aktarım günü yukarıda. İzleme kaynağı ziyaret kaydıdır, bakılmaz.
INSERT INTO u
SELECT ulke, il, hazir_tablo.tek(array_agg(bolge_no)), 'su', kaynak, tarih_ham, 'toplu tarih', sum(n), format('%s bölgede su kayıtlarının neredeyse hepsi aynı güne yazılmış: %s kayıt, %s%s, sahaya gidilen gün olmayabilir', count(*), sum(n), tarih_ham, CASE WHEN to_char(tarih_ham, 'MM-DD') = '01-01' THEN ' (yılın ilk günü, kaynak yalnız yılı yazmış olabilir)' ELSE '' END)
FROM (SELECT ulke, il, bolge_no, kaynak, tarih_ham, count(*) n, sum(count(*)) OVER (PARTITION BY bolge_no, kaynak) toplam FROM sk WHERE bolge_no IS NOT NULL AND tarih_ham IS NOT NULL AND kaynak NOT IN (SELECT kaynak FROM temiz.izleme_kaynagi) AND tarih_ham IS DISTINCT FROM toplu_gun AND tarih_ham <= olcu_gunu GROUP BY 1, 2, 3, 4, 5) g
WHERE n >= 20 AND n >= 0.8 * toplam GROUP BY ulke, il, kaynak, tarih_ham;

-- Su durumu boş ya da bilinmiyor. Durumu hiç yazmayan kaynak (örneğin GRID3) kaynak_durumu'nda anlatılır. Bir ilde bir yılın çoğu boşsa ayrı tür.
INSERT INTO u
SELECT ulke, il, hazir_tablo.tek(array_agg(DISTINCT bolge_no)), 'su', kaynak, max(tarih_ham) FILTER (WHERE tarih_ham <= olcu_gunu), CASE WHEN ani THEN 'ani boş değer' ELSE 'boş değer' END, count(*) FILTER (WHERE bos),
  format('%s su kaydında suyun olup olmadığı boş ya da bilinmiyor (', count(*) FILTER (WHERE bos)) || CASE WHEN ani THEN format('%s yılındaki %s kaydın yüzde %s kadarı', min(yil), count(*), round(100.0 * count(*) FILTER (WHERE bos) / count(*))) ELSE hazir_tablo.pay(count(*) FILTER (WHERE bos), count(*)) END || '), su var ya da yok sayılmadı'
FROM (SELECT *, bos_yil >= 20 AND bos_yil >= 0.5 * n_yil ani FROM (SELECT *, count(*) FILTER (WHERE bos) OVER w bos_yil, count(*) OVER w n_yil FROM (SELECT *, durum IS NULL OR durum = 'bilinmiyor' bos, extract(year FROM tarih_ham)::int yil FROM sk WHERE kaynak IN (SELECT kaynak FROM temiz.su_kaydi WHERE durum IS NOT NULL GROUP BY 1)) x WINDOW w AS (PARTITION BY kaynak, ulke, il, yil)) y) z
GROUP BY ulke, il, kaynak, ani, CASE WHEN ani THEN yil END HAVING count(*) FILTER (WHERE bos) > 0;

-- Konum
INSERT INTO u
SELECT ulke, NULL, NULL, 'su', kaynak, max(tarih_ham), tur, count(*), format('%s su kaydının ', count(*)) || CASE tur WHEN 'boş konum' THEN 'konumu boş, hiçbir bölgeye yazılamadı' WHEN 'ülke dışı konum' THEN format('konumu ülke sınırının dışında (en uzağı %s km), hiçbir bölgeye yazılmadı', round(max(km)))
  ELSE 'konumu sınırda ya da hiçbir FEWS NET bölgesine düşmüyor (sınırdan en çok ' || ceil(max(km)) || ' km), bölge sayılarına girmedi' END || format(' (kaynağın bu ülkedeki %s satırının parçası)', min(n))
FROM (SELECT s.*, t.n, CASE WHEN s.konum_ham IS NULL THEN 'boş konum' WHEN s.km > coalesce(k.km, (SELECT km FROM temiz.konum_siniri WHERE kaynak = 'varsayilan')) THEN 'ülke dışı konum' ELSE 'bölgeye düşmeyen konum' END tur
  FROM (SELECT ulke, kaynak, tarih_ham, konum_ham, il, temiz.sinira_km(konum, ulke) km FROM sk WHERE bolge_no IS NULL) s LEFT JOIN temiz.konum_siniri k USING (kaynak) JOIN (SELECT ulke, kaynak, sum(n) n FROM st GROUP BY 1, 2) t USING (ulke, kaynak)) x
WHERE tur <> 'bölgeye düşmeyen konum' OR (SELECT il FROM temiz.ayar) IS NULL GROUP BY ulke, kaynak, tur;
-- Kuyunun yeri ziyaretlerin ortancası alındı: ortancadan 5 km'den uzak yazılmış ziyaretler
INSERT INTO u
SELECT ulke, il, hazir_tablo.tek(array_agg(DISTINCT bolge_no)), 'su', kaynak, max(tarih_ham), 'konum kayması', count(*), format('%s ziyarette kuyunun konumu öteki ziyaretlerinden 5 km''den uzağa yazılmış (%s kuyu, en uzağı %s km), kuyu ziyaretlerin ortancasına kondu', count(*), count(DISTINCT nokta), round(max(ST_Distance(konum::geography, konum_ham::geography)) / 1000))
FROM sk WHERE konum IS DISTINCT FROM konum_ham AND ST_Distance(konum::geography, konum_ham::geography) > 5000 GROUP BY ulke, il, kaynak;
INSERT INTO u
SELECT ulke, il, hazir_tablo.tek(array_agg(DISTINCT bolge_no)), 'su', kaynak, max(son), 'aynı konuma yığılma', sum(n), format('%s ayrı su noktası %s yerde birebir aynı konumla yazılmış, gerçek yerleri bilinmiyor olabilir', sum(n), count(*))
FROM (SELECT ulke, il, bolge_no, kaynak, max(tarih_ham) son, count(DISTINCT nokta) n FROM sk WHERE konum_ham IS NOT NULL GROUP BY ulke, il, bolge_no, kaynak, konum_ham HAVING count(DISTINCT nokta) >= 5) x GROUP BY ulke, il, kaynak;

-- Birbirini tutmayan su kayıtları
INSERT INTO u
SELECT b.ulke, b.il, b.bolge_no, 'su', 'birden çok su kaynağı', NULL, 'çelişen kayıt', c.cift, format('Aynı yer için %s bir yıl içinde biri su var öteki su yok yazmış (%s yer), hangisinin doğru olduğu bilinmiyor', c.kurumlar, c.cift) FROM hazir_tablo.su_celiski c JOIN temiz.bolge b USING (bolge_no);
INSERT INTO u
SELECT ulke, il, hazir_tablo.tek(array_agg(DISTINCT bolge_no)), 'su', kaynak, max(tarih_ham), 'çelişen kayıt', sum(n), format('Aynı kaynak aynı yer ve gün için hem su var hem su yok yazmış (%s yer ve gün, %s satır), hangisinin doğru olduğu bilinmiyor', count(*), sum(n))
FROM (SELECT ulke, il, bolge_no, kaynak, tarih_ham, count(*) n FROM sk WHERE durum IN ('su var', 'su yok') AND konum_ham IS NOT NULL AND tarih_ham IS NOT NULL GROUP BY ulke, il, bolge_no, kaynak, tarih_ham, konum_ham HAVING count(DISTINCT durum) > 1) x GROUP BY ulke, il, kaynak;
INSERT INTO u
SELECT s.ulke, s.il, hazir_tablo.tek(array_agg(DISTINCT s.bolge_no)), 'su', s.kaynak, max(s.tarih_ham), 'geçersiz kod', count(*), format('%s su kaydının ülke kodu (%s) dosyanın ülkesiyle tutmuyor, kaydın hangi ülkeye ait olduğu kuşkulu', count(*), string_agg(DISTINCT coalesce(h.clean_country_id, 'boş'), ', '))
FROM ham.wpdx h JOIN sk s ON (s.kaynak, s.ulke, s.kayit_no) = ('WPdx', h.ulke, h.row_id) WHERE h.clean_country_id IS DISTINCT FROM h.ulke GROUP BY s.ulke, s.il, s.kaynak;

-- ---- açlık ----
CREATE TEMP TABLE ak ON COMMIT DROP AS
WITH kod AS (SELECT ulke, mode() WITHIN GROUP (ORDER BY country_code) kod FROM ham.fews_aclik GROUP BY 1)
SELECT h.ulke, b.il, b.bolge_no, h.fnid, h.unit_type, h.scenario, h.value::numeric d, h.description ad, h.reporting_date::date t, h.projection_start::date bas, h.projection_end::date bit, h.country_code, k.kod
FROM ham.fews_aclik h JOIN kod k USING (ulke) LEFT JOIN temiz.bolge b ON b.bolge_no = h.fnid WHERE h.unit_type NOT LIKE 'admin%';
CREATE TEMP TABLE gozlem ON COMMIT DROP AS SELECT ulke, t, row_number() OVER (PARTITION BY ulke ORDER BY t DESC) sira FROM (SELECT DISTINCT ulke, t FROM ak WHERE scenario = 'CS' AND unit_type LIKE 'fsc%') x;
ANALYZE ak;
INSERT INTO u
SELECT ulke, il, hazir_tablo.tek(array_agg(DISTINCT bolge_no)), 'açlık', 'FEWS NET', date_trunc('month', t)::date, k.tur, count(*), format(k.metin, count(*), to_char(t, 'YYYY-MM'), min(k.ek))
FROM ak, sabit a, LATERAL (VALUES
  ('gelecek tarih', scenario = 'CS' AND t > a.olcu_gunu, '%s satırda gözlem ayı (%s) ölçü gününden sonra, gözlem gelecekten olamaz', ''),
  ('boş değer', d IS NULL OR d IN (88, 99), '%s satırda açlık düzeyi boş ya da "düzey yok" kodu (rapor %s, birim türü %s), bölge sayımına girmedi', CASE unit_type WHEN 'national_park' THEN 'milli park' WHEN 'idp_camp' THEN 'kamp' ELSE 'bölge' END),
  ('çelişen değer', d BETWEEN 1 AND 5 AND split_part(coalesce(ad, 'boş'), ' &', 1) <> (ARRAY['Minimal', 'Stressed', 'Crisis', 'Emergency', 'Famine'])[d::int], '%s satırda düzeyin sayısı ile adı birbirini tutmuyor (rapor %s, örnek: %s), hangisinin doğru olduğu bilinmiyor', d || ' yazıyor ama adı ' || coalesce(ad, 'boş')),
  ('dönem uyumsuzluğu', bit < bas OR scenario = 'CS' AND bas <> t OR scenario LIKE 'ML%' AND bas < t, '%s satırda dönemin günleri rapor ayıyla (%s) ya da birbiriyle tutmuyor (örnek dönem: %s)', bas || ' ile ' || bit || ' arası'),
  ('geçersiz kod', country_code IS DISTINCT FROM kod OR left(fnid, 2) <> kod, '%s satırda bölge ya da ülke kodu ülkenin koduyla tutmuyor (rapor %s, örnek: %s)', fnid)) k(tur, var, metin, ek)
WHERE k.var GROUP BY ulke, il, t, k.tur, k.metin;
-- En yeni gözlemin tablodaki bölgesi sınır dosyasında yok, ya da önceki gözlemdeki bölge en yenisinde yok
INSERT INTO u
SELECT ulke, NULL, NULL, 'açlık', 'FEWS NET', date_trunc('month', max(t))::date, 'geçersiz kod', count(*), format('En yeni gözlemde düzeyi yazılı %s bölgenin kodu sınır dosyasında bulunamadı (örnek: %s), bölge özetine giremedi', count(*), min(fnid))
FROM ak JOIN gozlem g USING (ulke, t) WHERE g.sira = 1 AND scenario = 'CS' AND unit_type LIKE 'fsc%' AND d BETWEEN 1 AND 5 AND bolge_no IS NULL AND (SELECT il FROM temiz.ayar) IS NULL GROUP BY ulke;
INSERT INTO u
SELECT o.ulke, NULL, NULL, 'açlık', 'FEWS NET', date_trunc('month', max(y.t))::date, 'eksik bölge', count(*), format('Önceki gözlemde (%s) olan %s bölgenin en yeni gözlemde (%s) satırı yok, örnek: %s', to_char(max(o.t), 'YYYY-MM'), count(*), to_char(max(y.t), 'YYYY-MM'), min(o.fnid))
FROM ak o JOIN gozlem g ON (g.ulke, g.t) = (o.ulke, o.t) AND g.sira = 2 JOIN gozlem y ON y.ulke = o.ulke AND y.sira = 1
WHERE o.scenario = 'CS' AND o.unit_type LIKE 'fsc%' AND NOT EXISTS (SELECT 1 FROM ak n WHERE (n.ulke, n.t, n.fnid, n.scenario) = (o.ulke, y.t, o.fnid, 'CS')) GROUP BY o.ulke;
INSERT INTO u
SELECT b.ulke, b.il, hazir_tablo.tek(array_agg(DISTINCT b.bolge_no)), 'açlık', 'FEWS NET', date_trunc('month', a.t)::date, 'çelişen değer', count(*), format('%s bölgede açlık tablosu ile sınır dosyası farklı düzey yazıyor (rapor %s, örnek: %s ile %s)', count(*), to_char(a.t, 'YYYY-MM'), min(a.d), min(h.value))
FROM ham.fews_bolge h JOIN ak a ON (a.fnid, a.scenario, a.t) = (h.fnid, h.scenario, h.reporting_date::date) JOIN temiz.bolge b ON b.bolge_no = h.fnid WHERE a.d <> h.value::numeric GROUP BY b.ulke, b.il, a.t;
INSERT INTO u
SELECT ulke, b.il, hazir_tablo.tek(array_agg(b.bolge_no)), 'açlık', 'FEWS NET', x.rapor_ayi, 'ani sıçrama', count(*), format('%s bölgede açlık düzeyi bir önceki gözleme göre 2 ya da daha çok basamak değişmiş (%s, örnek: %s düzeyinden %s düzeyine), düzeltilmedi', count(*), to_char(x.rapor_ayi, 'YYYY-MM'), min(x.once), min(x.duzey))
FROM (SELECT birim_no, rapor_ayi, duzey, lag(duzey) OVER (PARTITION BY birim_no ORDER BY rapor_ayi, yardim_dahil) once FROM temiz.aclik WHERE tur = 'gözlem' AND NOT kamp) x JOIN temiz.bolge b ON b.bolge_no = x.birim_no WHERE abs(x.duzey - x.once) >= 2 GROUP BY ulke, b.il, x.rapor_ayi;
INSERT INTO u
SELECT a.ulke, b.il, hazir_tablo.tek(array_agg(b.bolge_no)), 'açlık', 'FEWS NET', a.rapor_ayi, 'çelişen kayıt', sum(a.n), format('%s bölgede aynı ay için hem yardım hesaba katılmış hem katılmamış düzey var (%s), yardımsız olanı kullanıldı', count(*), to_char(a.rapor_ayi, 'YYYY-MM'))
FROM (SELECT ulke, birim_no, rapor_ayi, tur, count(*) n FROM temiz.aclik GROUP BY 1, 2, 3, 4 HAVING count(*) > 1) a JOIN temiz.bolge b ON b.bolge_no = a.birim_no GROUP BY a.ulke, b.il, a.rapor_ayi;

-- IPC: il, alanın ya da üst alanın adı FEWS NET ilinin adıyla aynıysa dolar
CREATE TEMP TABLE ipc_yer ON COMMIT DROP AS
WITH il AS MATERIALIZED (SELECT DISTINCT ulke, il, lower(il) k FROM temiz.bolge) SELECT i.*, coalesce(a.il, b.il) il FROM temiz.ipc i LEFT JOIN il a ON (a.ulke, a.k) = (i.ulke, lower(i.ust_alan)) LEFT JOIN il b ON (b.ulke, b.k) = (i.ulke, lower(i.alan));
INSERT INTO u
SELECT ulke, il, NULL, 'açlık', 'IPC', max(analiz), k.tur, count(*), format(k.metin, count(*), to_char(max(analiz), 'YYYY-MM'), min(alan))
FROM ipc_yer, sabit a, LATERAL (VALUES
  ('gelecek tarih', analiz > a.olcu_gunu, '%s IPC satırında analiz ayı (%s) ölçü gününden sonra, örnek alan: %s'),
  ('dönem uyumsuzluğu', bitis < baslangic, '%s IPC satırında dönem başlamadan bitiyor (son analiz %s, örnek alan: %s)'),
  ('çelişen değer', abs(d3 + d4 + d5 - d3_ustu) > 1 OR d3_ustu > kisi OR abs(pay_d3_ustu - d3_ustu::float8 / nullif(kisi, 0)) > 0.02 OR abs(coalesce(d1, 0) + d2 + d3 + coalesce(d4, 0) + coalesce(d5, 0) - kisi) > greatest(10, 0.02 * kisi), '%s IPC satırında düzeylerin kişi sayıları toplamı ya da yüzdesi tutmuyor (son analiz %s, örnek alan: %s)'),
  ('boş değer', d1 IS NULL AND d2 IS NULL AND d3 IS NULL, '%s IPC satırında kişilerin düzeylere dağılımı yazılmamış (son analiz %s, örnek alan: %s), yalnız 3 ve üstünün toplamı var')) k(tur, var, metin)
WHERE k.var GROUP BY ulke, il, k.tur, k.metin, analiz >= a.olcu_gunu - 365;
INSERT INTO u
SELECT ulke, NULL, NULL, 'açlık', 'IPC', max(to_date(a, 'Mon YYYY')), 'çelişen kayıt', sum(n), format('Aynı alan, dönem ve düzey için birbirini tutmayan %s IPC satırı var (örnek alan: %s), en büyüğü alındı', sum(n), min(r))
FROM (SELECT ulke, "Date of analysis" a, "Area" r, count(*) n FROM ham.ipc GROUP BY ulke, "Date of analysis", "Level 1", "Area", "Validity period", "From", "To", "Phase" HAVING count(DISTINCT "Number") > 1) x GROUP BY ulke;

-- ---- fiyat ----
CREATE TEMP TABLE fy ON COMMIT DROP AS
SELECT f.*, p.ulke, p.ad pazar, p.bolge_no, b.il, f.ay >= s.gecerli guncel FROM temiz.fiyat f JOIN temiz.pazar p USING (pazar_no) LEFT JOIN temiz.bolge b USING (bolge_no), hazir_tablo.ay_siniri s;
CREATE INDEX ON fy (pazar_no, urun, mense, tur, para, satis_birimi, kurum, ay);
ANALYZE fy;
INSERT INTO u
SELECT ulke, il, bolge_no, 'fiyat', kaynak, max(ay), 'gelecek tarih', count(*), format('%s pazarında %s için %s fiyatın ayı ölçü gününden sonra (%s ayına kadar)', pazar, urun, count(*), to_char(max(ay), 'YYYY-MM')) FROM fy, sabit a WHERE ay > a.olcu_gunu GROUP BY ulke, il, bolge_no, kaynak, pazar, urun;
-- Aynı ayın ülke ortancasından çok ayrı fiyat: temiz.fiyat.supheli
INSERT INTO u
WITH o AS (SELECT kaynak, ulke, urun, mense, tur, para, birim, ay, percentile_cont(0.5) WITHIN GROUP (ORDER BY fiyat) orta FROM fy GROUP BY 1, 2, 3, 4, 5, 6, 7, 8)
SELECT f.ulke, il, bolge_no, 'fiyat', f.kaynak, max(ay), CASE WHEN f.supheli LIKE 'birim,%' THEN 'birim tutarsızlığı' ELSE 'fiyat sıçraması' END, count(*),
  format('%s pazarında %s için %s fiyat ', pazar, urun, count(*)) || CASE WHEN f.supheli LIKE 'birim,%' THEN 'kaynağın kendi kilogram ya da litre fiyatını tutmuyor, birimi yanlış olabilir' ELSE 'aynı ayın ülke ortancasından en az ' || max(a.supheli_kat) || ' kat ayrı, birim hatası olabilir' END
  || format(' (en yenisi %s: %s %s, ülke ortancası %s), kullanılmadı', to_char(max(ay), 'YYYY-MM'), hazir_tablo.kisa((array_agg(fiyat ORDER BY ay DESC))[1]), min(para), hazir_tablo.kisa((array_agg(orta ORDER BY ay DESC))[1]))
FROM fy f JOIN o USING (kaynak, ulke, urun, mense, tur, para, birim, ay), sabit a WHERE f.supheli IS NOT NULL GROUP BY f.ulke, il, bolge_no, f.kaynak, pazar, urun, f.supheli LIKE 'birim,%', guncel, CASE WHEN guncel AND f.supheli NOT LIKE 'birim,%' THEN ay END;   -- görünümlerdeki aylar tek tek, eskiler toplu
-- Kendi serisinden kopan fiyat: önceki altı ayın ortancasından en az 3 kat ayrı. Ortanca kuralı az pazarlı üründe çalışmaz, bu onu tamamlar. Silinmez, görünümlerde durur.
INSERT INTO u
SELECT ulke, il, bolge_no, 'fiyat', kaynak, max(ay), 'ani fiyat değişimi', count(*), format('%s pazarında %s için %s fiyat, aynı serinin önceki altı ayının ortancasından en az 3 kat ayrı (en yenisi %s: %s %s, önceki ortanca %s), silinmedi ve görünümlerde duruyor', pazar, urun, count(*), to_char(max(ay), 'YYYY-MM'), hazir_tablo.kisa((array_agg(fiyat ORDER BY ay DESC))[1]), min(para), hazir_tablo.kisa((array_agg(orta ORDER BY ay DESC))[1]))
FROM (SELECT f.*, o.orta FROM fy f CROSS JOIN LATERAL (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY g.fiyat) orta FROM fy g WHERE (g.pazar_no, g.urun, g.mense, g.tur, g.para, g.satis_birimi, g.kurum) = (f.pazar_no, f.urun, f.mense, f.tur, f.para, f.satis_birimi, f.kurum) AND g.ay < f.ay AND g.ay >= f.ay - interval '6 months' AND g.supheli IS NULL) o WHERE f.guncel AND f.supheli IS NULL) x
WHERE greatest(fiyat / orta, orta / fiyat) >= 3 GROUP BY ulke, il, bolge_no, kaynak, pazar, urun, ay;
-- Para birimi: ülkenin o kaynaktaki satırlarının yüzde 5'inden azında geçen para, ve WFP'nin dolar karşılığı aynı ayın kurundan 2 kat ayrı olan fiyat
INSERT INTO u
SELECT ulke, il, bolge_no, 'fiyat', kaynak, max(ay), 'para birimi tutarsızlığı', count(*), format('%s pazarında %s fiyatın para birimi %s yazılmış, bu ülkede bu kaynağın neredeyse hiç kullanmadığı bir birim', pazar, count(*), para)
FROM (SELECT *, count(*) OVER (PARTITION BY ulke, kaynak, para) n, count(*) OVER (PARTITION BY ulke, kaynak) toplam FROM fy) x WHERE n < 0.05 * toplam GROUP BY ulke, il, bolge_no, kaynak, pazar, para, guncel;
INSERT INTO u
WITH h AS (SELECT w.ulke, 'WFP:' || market_id pazar_no, commodity urun, currency para, date_trunc('month', date::date)::date ay, price::float8 f, usdprice::float8 usd FROM ham.wfp w JOIN temiz.ulke k ON k.kod = w.ulke WHERE NOT k.kullanma ? 'wfp' AND price::float8 > 0),
kur AS (SELECT ulke, para, ay, percentile_cont(0.5) WITHIN GROUP (ORDER BY f / usd) kur FROM h WHERE usd >= 1 GROUP BY 1, 2, 3)
SELECT h.ulke, b.il, p.bolge_no, 'fiyat', 'WFP', max(h.ay), 'para birimi tutarsızlığı', count(*), format('%s pazarında %s için %s fiyatın dolar karşılığı aynı ayın kurunu tutmuyor (en yenisi %s: %s %s, kaynağa göre %s dolar, kura göre %s dolar), fiyat ya da para birimi yanlış olabilir', p.ad, h.urun, count(*), to_char(max(h.ay), 'YYYY-MM'),
  hazir_tablo.kisa((array_agg(f ORDER BY h.ay DESC))[1]), min(h.para), hazir_tablo.kisa((array_agg(usd ORDER BY h.ay DESC))[1]), hazir_tablo.kisa((array_agg(f / kur ORDER BY h.ay DESC))[1]))
FROM h JOIN kur USING (ulke, para, ay) JOIN temiz.pazar p USING (pazar_no) LEFT JOIN temiz.bolge b USING (bolge_no), hazir_tablo.ay_siniri s
WHERE abs(usd - f / kur) > 1 AND (usd = 0 OR f / usd NOT BETWEEN kur / 2 AND kur * 2) GROUP BY h.ulke, b.il, p.bolge_no, p.ad, h.urun, h.ay >= s.gecerli, CASE WHEN h.ay >= s.gecerli THEN h.ay END;

-- Kaynağın ham fiyat satırları: boş değer, çevrilemeyen birim, çelişen belge
CREATE TEMP TABLE hf ON COMMIT DROP AS
SELECT h.*, p.ad pazar, p.bolge_no, b.il FROM (
  SELECT w.ulke, 'WFP' kaynak, 'WFP:' || market_id pazar_no, commodity urun, unit, date_trunc('month', date::date)::date ay, price deger, false atilan FROM ham.wfp w JOIN temiz.ulke k ON k.kod = w.ulke WHERE NOT k.kullanma ? 'wfp' UNION ALL
  SELECT ulke, 'FEWS NET', 'FEWS:' || market_id::numeric::int, product, unit, date_trunc('month', period_date::date)::date, value, source_document LIKE a.atilan_belge FROM ham.fews_fiyat, sabit a WHERE price_type NOT IN ('Wage', 'Export')) h
LEFT JOIN temiz.pazar p USING (pazar_no) LEFT JOIN temiz.bolge b USING (bolge_no);
ANALYZE hf;
INSERT INTO u
SELECT ulke, il, hazir_tablo.tek(array_agg(DISTINCT bolge_no)), 'fiyat', kaynak, max(ay), CASE WHEN ani THEN 'ani boş değer' ELSE 'boş değer' END, count(*), CASE WHEN ani THEN format('%s fiyat satırının değeri boş, %s ile %s arasındaki %s ayda satırların çoğu boş (ilin olağan boş oranı yüzde %s), geçen yılla kıyas kurulamayabilir', count(*), to_char(min(ay), 'YYYY-MM'), to_char(max(ay), 'YYYY-MM'), count(DISTINCT ay), round(100 * min(pay)))
  ELSE format('%s fiyat satırının değeri boş (%s), sıfır sayılmadı', count(*), hazir_tablo.pay(count(*), min(toplam))) END
FROM (SELECT *, n_ay >= 5 AND bos_ay >= 0.5 * n_ay AND bos_ay::float8 / n_ay >= pay + 0.3 ani FROM (
  SELECT *, count(*) OVER a n_ay, count(*) FILTER (WHERE deger IS NULL) OVER a bos_ay, count(*) OVER i toplam, count(*) FILTER (WHERE deger IS NULL) OVER i ::float8 / count(*) OVER i pay FROM hf WINDOW a AS (PARTITION BY ulke, kaynak, il, ay), i AS (PARTITION BY ulke, kaynak, il)) x) y, hazir_tablo.ay_siniri s
WHERE deger IS NULL GROUP BY ulke, il, kaynak, ani, ay >= s.gecerli;
INSERT INTO u
SELECT ulke, NULL, NULL, 'fiyat', kaynak, max(ay), 'çevrilemeyen birim', count(*), format('%s fiyat satırının birimi (%s) kilograma ya da litreye çevrilemiyor, bu satırlar hiç alınmadı, ürünlerden biri: %s', count(*), unit, mode() WITHIN GROUP (ORDER BY urun))
FROM hf JOIN temiz.birim r ON r.ham = hf.unit WHERE r.birim IS NULL AND NOT atilan GROUP BY ulke, kaynak, unit;
INSERT INTO u
SELECT ulke, NULL, NULL, 'fiyat', kaynak, max(ay), 'çelişen kayıt', count(*), format('%s fiyat satırı aynı ürünün ikinci serisi (resmi olmayan satış) olarak geldi ve atıldı, ürünler: %s', count(*), string_agg(DISTINCT urun, ', ')) FROM hf WHERE atilan GROUP BY ulke, kaynak;
INSERT INTO u
SELECT ulke, il, bolge_no, 'fiyat', kaynak, max(ay), 'çelişen kayıt', sum(n), format('%s pazarında %s için aynı ayda satış birimine göre kilogram fiyatı en az 2 kat ayrı (%s ay)', pazar, urun, count(*))
FROM (SELECT ulke, il, bolge_no, kaynak, pazar, urun, ay, count(*) n FROM fy WHERE supheli IS NULL AND guncel GROUP BY ulke, il, bolge_no, kaynak, pazar, urun, ay, mense, tur, para, kurum HAVING max(fiyat) / min(fiyat) >= 2) x GROUP BY ulke, il, bolge_no, kaynak, pazar, urun;
INSERT INTO u SELECT b.ulke, b.il, b.bolge_no, 'fiyat', 'WFP ile FEWS NET', f.ay, 'çelişen kayıt', 2, f.celiski FROM hazir_tablo.bolge_fiyat f JOIN temiz.bolge b USING (bolge_no) WHERE f.celiski IS NOT NULL;
-- Pazarın yeri
INSERT INTO u
SELECT p.ulke, NULL, NULL, 'fiyat', p.kaynak, max(f.ay), CASE WHEN p.konum IS NULL THEN 'boş konum' WHEN p.km > coalesce(k.km, v.km) THEN 'ülke dışı konum' ELSE 'bölgeye düşmeyen konum' END, count(f.ay), format('%s pazarının konumu %s, %s fiyat satırı bir bölgenin ya da ilin pazarı olarak sayılmadı', p.ad, CASE WHEN p.konum IS NULL THEN 'boş' WHEN p.km > coalesce(k.km, v.km) THEN format('ülke sınırının %s km dışında', round(p.km)) ELSE 'hiçbir FEWS NET bölgesine düşmüyor' END, count(f.ay))
FROM (SELECT *, temiz.sinira_km(konum, ulke) km FROM temiz.pazar WHERE bolge_no IS NULL) p JOIN fy f USING (pazar_no) LEFT JOIN temiz.konum_siniri k ON k.kaynak = p.kaynak JOIN temiz.konum_siniri v ON v.kaynak = 'varsayilan'
WHERE p.konum IS NULL OR p.km > coalesce(k.km, v.km) OR (SELECT il FROM temiz.ayar) IS NULL GROUP BY p.ulke, p.kaynak, p.ad, p.pazar_no, p.konum, p.km, k.km, v.km;
INSERT INTO u
SELECT ulke, il, bolge_no, 'fiyat', kaynak, max(son), 'çelişen kayıt', sum(n), format('%s pazarı kaynakta %s ayrı ad ya da konumla yazılmış, en yenisi alındı', min(ad), count(*))
FROM (SELECT p.ulke, b.il, p.bolge_no, p.kaynak, p.pazar_no, p.ad, max(h.ay) son, count(*) n FROM (SELECT 'WFP:' || market_id pazar_no, market, longitude, latitude, date::date ay FROM ham.wfp UNION ALL SELECT 'FEWS:' || market_id::numeric::int, market, longitude, latitude, period_date::date FROM ham.fews_fiyat) h JOIN temiz.pazar p USING (pazar_no) LEFT JOIN temiz.bolge b USING (bolge_no)
  GROUP BY p.ulke, b.il, p.bolge_no, p.kaynak, p.pazar_no, p.ad, h.market, h.longitude, h.latitude) x GROUP BY ulke, il, bolge_no, kaynak, pazar_no HAVING count(*) > 1;
-- Kuyu başı su fiyatı
CREATE TEMP TABLE kf ON COMMIT DROP AS SELECT k.*, coalesce(e.il, k.bolge_adi) il, count(*) OVER (PARTITION BY k.ulke, k.bolge_adi) n, lag(fiyat_usd_200l) OVER (PARTITION BY k.ulke, k.kuyu, fiyat_usd_200l IS NULL ORDER BY tarih) once FROM temiz.kuyu_fiyati k LEFT JOIN temiz.il_esi e ON (e.ulke, e.kaynaktaki_ad) = (k.ulke, k.bolge_adi);
INSERT INTO u
SELECT ulke, il, NULL, 'fiyat', kaynak, max(tarih), k.tur, count(*), format(k.metin, count(*), count(DISTINCT kuyu), hazir_tablo.kisa(min(fiyat_ham)), hazir_tablo.kisa(max(fiyat_ham))) || ' (' || hazir_tablo.pay(count(*), min(n)) || ')'
FROM kf, sabit a, LATERAL (VALUES
  ('olmayacak değer', fiyat_ham < 0 OR fiyat_ham >= a.su_fiyat_ust, '%s ziyarette 200 litre suyun fiyatı eksi ya da olmayacak kadar yüksek (%s kuyu, %s ile %s dolar arası), giriş hatası sayılıp boşa çevrildi'),
  ('sıfır değer', fiyat_ham = 0, '%s ziyarette su fiyatı sıfır yazılmış (%s kuyu), bedava mı boş mu bilinmediği için boşa çevrildi'),
  ('boş değer', fiyat_ham IS NULL, '%s ziyarette su fiyatı boş (%s kuyu)'),
  ('ani fiyat değişimi', greatest(fiyat_usd_200l / once, once / fiyat_usd_200l) >= 5, '%s ziyarette kuyunun su fiyatı bir önceki ziyarete göre en az 5 kat değişmiş (%s kuyu, %s ile %s dolar arası), silinmedi')) k(tur, var, metin)
WHERE k.var GROUP BY ulke, il, kaynak, k.tur, k.metin;
INSERT INTO u
SELECT ulke, NULL, NULL, 'fiyat', kaynak, max(son), 'çelişen kayıt', sum(n), format('%s izleme kuyusu ziyaretten ziyarete ayrı illere yazılmış, en çok yazılan il alındı', count(*)) FROM (SELECT ulke, kaynak, max(tarih) son, count(*) n FROM temiz.kuyu_fiyati GROUP BY ulke, kaynak, kuyu HAVING count(DISTINCT ham_il) > 1) x GROUP BY ulke, kaynak;

-- ---- kuraklık. İlçenin yeri, alanının en çoğunu kapladığı FEWS NET bölgesinin ili ----
CREATE TEMP TABLE ik ON COMMIT DROP AS
SELECT i.*, y.il, y.bolge_no, lag(spei3) OVER w spei3_once, lag(sicaklik_c) OVER w sicaklik_once, lag(ay) OVER w ay_once, count(*) FILTER (WHERE spei3 = 0) OVER g sifir, count(*) OVER (PARTITION BY ulke, ay, spei3) ayni, count(spei3) OVER g dolu3, count(spei12) OVER g dolu12, count(yagis_mm) OVER g doluy, count(sicaklik_c) OVER g dolus, count(*) OVER g n
FROM temiz.iklim i LEFT JOIN (SELECT DISTINCT ON (p.ilce_no) p.ilce_no, b.il, b.bolge_no FROM temiz.iklim_payi p JOIN temiz.bolge b ON b.bolge_no = p.hedef WHERE p.tur = 'bölge' ORDER BY p.ilce_no, p.pay * ST_Area(b.geom) DESC) y USING (ilce_no)
WINDOW w AS (PARTITION BY ilce_no ORDER BY ay), g AS (PARTITION BY ulke, ay);
INSERT INTO u
SELECT ulke, il, hazir_tablo.tek(array_agg(DISTINCT bolge_no)), 'kuraklık', 'Kağıttaki Orman iklim', max(ay), k.tur, count(*), format(k.metin, count(*), to_char(min(ay), 'YYYY-MM'), to_char(max(ay), 'YYYY-MM'), hazir_tablo.kisa(min(k.d)), hazir_tablo.kisa(max(k.d)))
FROM ik, sabit a, LATERAL (VALUES
  ('gelecek tarih', ay > a.olcu_gunu, '%s ilçe-ay değerinin ayı ölçü gününden sonra (%s ile %s arası)', NULL::float8),
  ('olmayacak değer', abs(spei3) >= 8 OR abs(spei12) >= 8, '%s ilçe-ay kuraklık değeri 8 ve üstü (%s ile %s arası, en az %s, en çok %s), bu kaynağın hata işaretidir', CASE WHEN abs(spei3) >= 8 THEN spei3 ELSE spei12 END),
  ('olmayacak değer', yagis_mm < 0 OR toprak_nemi NOT BETWEEN 0 AND 1 OR sicaklik_c NOT BETWEEN -20 AND 60, '%s ilçe-ay satırında yağış eksi, toprak nemi 0-1 dışı ya da sıcaklık olmayacak bir değer (%s ile %s arası)', NULL),
  ('aşırı değer', abs(spei3) >= 5 AND abs(spei3) < 8 OR abs(spei12) >= 5 AND abs(spei12) < 8, '%s ilçe-ay kuraklık değeri 5 ile 8 arasında (%s ile %s arası, en az %s, en çok %s), bu ölçekte neredeyse görülmez, büyüklüğüne güvenilmez', CASE WHEN abs(spei3) >= 5 THEN spei3 ELSE spei12 END),
  ('ani sıçrama', ay_once = (ay - interval '1 month')::date AND (abs(spei3 - spei3_once) >= 4 OR abs(sicaklik_c - sicaklik_once) >= 12), '%s ilçe-ay satırında SPEI-3 bir ayda en az 4 puan ya da sıcaklık en az 12 derece değişmiş (%s ile %s arası)', NULL),
  ('ani boş değer', spei3 IS NULL AND dolu3 > 0 OR spei12 IS NULL AND dolu12 > 0 OR yagis_mm IS NULL AND doluy > 0 OR sicaklik_c IS NULL AND dolus > 0, '%s ilçe-ay satırında kuraklık, yağış ya da sıcaklık boş (%s ile %s arası), oysa ülkenin öteki ilçelerinde aynı ayın değeri var', NULL),
  ('aynı değer', spei3 = 0 AND sifir >= 5 OR spei3 <> 0 AND ayni >= 5, '%s ilçe-ay satırında kuraklık değeri birçok ilçede birebir aynı ya da tam sıfır (%s ile %s arası, en az %s, en çok %s), ölçüm değil doldurma olabilir', spei3)) k(tur, var, metin, d)
WHERE k.var GROUP BY ulke, il, k.tur, k.metin;
INSERT INTO u
SELECT x.ulke, y.il, hazir_tablo.tek(array_agg(DISTINCT y.bolge_no)), 'kuraklık', 'Kağıttaki Orman iklim', to_date(max(ay), 'YYYY-MM'), 'çelişen kayıt', sum(n), format('Aynı ilçe, ay ve gösterge için birbirini tutmayan %s iklim satırı var, en büyüğü alındı', sum(n))
FROM (SELECT ulke, k, gosterge, ay, count(*) n FROM ham.iklim GROUP BY 1, 2, 3, 4 HAVING count(DISTINCT deger) > 1) x LEFT JOIN (SELECT DISTINCT ilce_no, il, bolge_no FROM ik) y ON y.ilce_no = x.k GROUP BY x.ulke, y.il;
INSERT INTO u
SELECT ulke, NULL, NULL, 'kuraklık', 'Kağıttaki Orman iklim', max(ay), 'geçersiz kod', count(*), format('%s iklim ilçesinin sınırı bulunamadı, değerleri hiçbir bölgeye aktarılamadı', count(DISTINCT ilce_no)) FROM temiz.iklim i WHERE NOT EXISTS (SELECT 1 FROM ham.iklim_sinir s WHERE s."shapeID" = i.ilce_no) GROUP BY ulke;
INSERT INTO u
SELECT b.ulke, b.il, b.bolge_no, 'kuraklık', 'Kağıttaki Orman iklim', NULL, 'yetersiz örtüşme', 1, 'Bölgenin yarısından azı iklim ilçeleriyle örtüşüyor, kuraklık değeri yazılmadı'
FROM temiz.bolge b WHERE EXISTS (SELECT 1 FROM temiz.iklim) AND NOT EXISTS (SELECT 1 FROM temiz.iklim_hedef i WHERE i.tur = 'bölge' AND i.hedef = b.bolge_no);

-- ---- sınır ----
INSERT INTO u
SELECT ulke, il, NULL, 'sınır', kaynak, NULL, 'onarılan çokgen', count(*), format('%s çokgenin çizimi bozuktu (kendini kesiyor), okunurken onarıldı, alanı çok az değişmiş olabilir', count(*)) FROM (
  SELECT ulke, NULL::text il, 'OCHA' kaynak FROM ham.ocha WHERE NOT ST_IsValid(geom) UNION ALL SELECT ulke, NULL, 'Kağıttaki Orman iklim' FROM ham.iklim_sinir WHERE NOT ST_IsValid(geom) UNION ALL
  SELECT h.ulke, b.il, 'FEWS NET' FROM ham.fews_bolge h JOIN temiz.bolge b ON b.bolge_no = h.fnid WHERE h.scenario = 'CS' AND NOT ST_IsValid(h.geom)) x GROUP BY ulke, il, kaynak;
INSERT INTO u
SELECT ulke, NULL, NULL, 'sınır', 'OCHA', NULL, 'geçersiz kod', count(*), format('%s ilçenin kodu ülkenin koduyla başlamıyor (%s), tartışmalı ya da yanlış yazılmış alan olabilir', count(*), string_agg(ad || ' ' || kod, ', ' ORDER BY kod))
FROM (SELECT i.*, mode() WITHIN GROUP (ORDER BY left(j.kod, 2)) onek FROM temiz.ilce i JOIN temiz.ilce j USING (ulke) GROUP BY i.kod) x WHERE left(kod, 2) <> onek GROUP BY ulke;
INSERT INTO u
WITH b AS MATERIALIZED (SELECT ulke, il, bolge_no, ST_PointOnSurface(geom) orta FROM temiz.bolge)
SELECT b.ulke, b.il, b.bolge_no, 'sınır', 'FEWS NET', NULL, 'ülke dışı konum', 1, 'Bölgenin ortası OCHA ülke sınırının dışında kalıyor, iki kaynağın sınırı burada tutmuyor' FROM b WHERE NOT EXISTS (SELECT 1 FROM temiz.ulke_parca p WHERE p.ulke = b.ulke AND ST_Intersects(p.geom, b.orta));
INSERT INTO u
SELECT h.ulke, NULL, NULL, 'sınır', 'FEWS NET', max(h.reporting_date::date), 'çelişen kayıt', count(*), format('%s bölge numarası sınır dosyasında aynı rapor için birden çok kez geçiyor, biri alındı', count(*)) FROM (SELECT ulke, fnid, reporting_date FROM ham.fews_bolge WHERE scenario = 'CS' GROUP BY 1, 2, 3 HAVING count(*) > 1) h GROUP BY h.ulke;
INSERT INTO u
SELECT ulke, NULL, NULL, 'sınır', 'FEWS NET', max(reporting_date::date), 'boş değer', count(*), format('Sınır dosyasında %s alanın açlık düzeyi yok (örnek: %s), bölge sayılmadı', count(*), min(geographic_unit_name)) FROM ham.fews_bolge h
WHERE scenario = 'CS' AND unit_type LIKE 'fsc%' AND (value IS NULL OR value::numeric NOT IN (1, 2, 3, 4, 5)) GROUP BY ulke;
INSERT INTO u
SELECT b.ulke, b.il, b.bolge_no, 'sınır', s.kaynak, s.son, 'sınır ötesi kuyu', s.kuyu, format('%s kaydındaki %s izleme kuyusunun konumu sınırın bu yanına düşüyor, bölgenin su yaşına katılmadı', s.ulke, s.kuyu) FROM hazir_tablo.sinir_kuyusu s JOIN temiz.bolge b USING (bolge_no);

-- Hiç alınmayan kaynak ve boş kalan ülke
INSERT INTO u
SELECT d.ulke, NULL, NULL, CASE d.tablo WHEN 'ipc' THEN 'açlık' WHEN 'wfp' THEN 'fiyat' WHEN 'fews_fiyat' THEN 'fiyat' WHEN 'iklim' THEN 'kuraklık' ELSE 'su' END, CASE d.tablo WHEN 'ipc' THEN 'IPC' WHEN 'wfp' THEN 'WFP' ELSE d.tablo END, NULL, 'kullanılmayan kaynak', sum(d.satir), format('Kaynağın bu ülkedeki %s satırı hiç alınmadı: %s', sum(d.satir), k.kullanma ->> d.tablo)
FROM ham.dosya d JOIN temiz.ulke k ON k.kod = d.ulke AND k.kullanma ? d.tablo GROUP BY d.ulke, d.tablo, k.kullanma;

-- ---- son tablo ----
-- "bilinen": ayarda sayısı yazılı, incelenmiş ve artmamış kusur (ayar/veritabani.toml [bilinen_uyari]) ya da ajanın gördüğü değerlerin döneminden eski kusur (fiyatta fiyat_yok_ay, açlık ve kuraklıkta bir yıl).
-- Sayı yerine bir kaynağın bir ülkedeki bütün satırları sayılır: biri bile artarsa o kaynak ve ülkedeki bütün satırlar asıl türüyle görünür, hangisinin yeni olduğu ayırt edilemez.
CREATE TABLE hazir_tablo.veri_uyarisi AS
SELECT u.ulke, u.il, u.bolge_no, u.konu, u.kaynak, u.donem, u.tur, u.eski OR sum(u.satir) FILTER (WHERE NOT u.eski) OVER (PARTITION BY u.tur, u.konu, u.kaynak, u.ulke) <= coalesce(b.adet, 0) bilinen, u.metin, u.satir::int satir
FROM (SELECT u.*, coalesce(CASE konu WHEN 'fiyat' THEN donem < s.gecerli WHEN 'açlık' THEN donem < s.taze WHEN 'kuraklık' THEN donem < s.taze END, false) eski FROM u, hazir_tablo.ay_siniri s) u
LEFT JOIN temiz.bilinen_uyari b ON (b.tur, b.konu, b.kaynak, b.ulke) = (u.tur, u.konu, u.kaynak, u.ulke);
ALTER TABLE hazir_tablo.veri_uyarisi ADD CHECK (satir > 0), ADD CHECK (konu IN ('açlık', 'su', 'kuraklık', 'fiyat', 'sınır')), ALTER ulke SET NOT NULL, ALTER kaynak SET NOT NULL, ALTER tur SET NOT NULL, ALTER bilinen SET NOT NULL, ALTER metin SET NOT NULL;
ANALYZE hazir_tablo.veri_uyarisi;
