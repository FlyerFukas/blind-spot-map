-- Temiz katmanın testleri. İhlal eden her satır temiz.ihlal'e yazılır, sayısı ayardaki "bilinen" sayıyı aşarsa kurulum durur (kur.py test_bak).
-- Tanınmayan durum, birim, sayı ve tarih buraya kalmaz: çevrilirken hata verir.
INSERT INTO temiz.test
SELECT 'gelecek_tarih', k, 'Tarihi ölçü gününden sonra olan kayıt' FROM unnest('{WPdx,GRID3,FEWS NET açlık,WFP,FEWS NET,iklim,IPC}'::text[]) k UNION ALL
SELECT 'ulke_disi_konum', k, 'Ülke sınırının olağandan uzağına düşen nokta' FROM unnest('{WPdx,GRID3,WFP,FEWS NET}'::text[]) k UNION ALL
SELECT 'konumsuz', k, 'Koordinatı boş kayıt' FROM unnest('{WPdx,GRID3,WFP,FEWS NET}'::text[]) k UNION ALL
SELECT 'supheli_fiyat', k, 'Aynı ayın ülke ortancasından çok ayrı kilogram fiyatı, birim hatası olabilir' FROM unnest('{WFP,FEWS NET}'::text[]) k UNION ALL
VALUES ('iki_sutun', 'FEWS NET açlık', 'Düzey sayısı ile düzeyin adı tutmuyor'), ('iki_sutun', 'FEWS NET sınır', 'Tablo ile sınır dosyası farklı düzey yazıyor'), ('iki_sutun', 'FEWS NET fiyat', 'Birimden hesaplanan fiyat kaynağın kendi kilogram fiyatıyla tutmuyor'),
  ('iki_sutun', 'IPC', '3+ sütunu 3, 4 ve 5 toplamına eşit değil'), ('iki_sutun', 'WPdx', 'Kaydın ülke kodu dosyanın ülkesi değil'), ('tarih_sirasi', 'FEWS NET açlık', 'Dönem bitmeden başlamıyor'), ('tarih_sirasi', 'IPC', 'Dönem bitmeden başlamıyor'),
  ('olmaz_deger', 'iklim', 'Kuraklık 8 ve üstü (kaynağın hata işareti), eksi yağış, 0-1 dışı toprak nemi, olmayacak sıcaklık'),
  ('sinirsiz_ilce', 'iklim', 'İklim tablosunda olup sınırı bulunamayan ilçe'), ('bos_kaynak', 'hepsi', 'Bir ülkede hiç bölge, açlık gözlemi ya da iklim yok');

INSERT INTO temiz.ihlal
SELECT 'gelecek_tarih', kaynak, kayit_no || ' ' || tarih_ham FROM temiz.su_kaydi, temiz.ayar WHERE tarih_ham > olcu_gunu UNION ALL
SELECT 'gelecek_tarih', 'FEWS NET açlık', birim_no || ' ' || rapor_ayi FROM temiz.aclik, temiz.ayar WHERE tur = 'gözlem' AND rapor_ayi > olcu_gunu UNION ALL
SELECT 'gelecek_tarih', kaynak, pazar_no || ' ' || ay FROM temiz.fiyat, temiz.ayar WHERE ay > olcu_gunu UNION ALL
SELECT 'gelecek_tarih', 'iklim', ilce_no || ' ' || ay FROM temiz.iklim, temiz.ayar WHERE ay > olcu_gunu UNION ALL
SELECT 'gelecek_tarih', 'IPC', alan || ' ' || analiz FROM temiz.ipc, temiz.ayar WHERE analiz > olcu_gunu UNION ALL
SELECT 'konumsuz', kaynak, kayit_no FROM temiz.su_kaydi WHERE konum_ham IS NULL UNION ALL
SELECT 'konumsuz', kaynak, pazar_no || ' ' || ad FROM temiz.pazar WHERE konum IS NULL UNION ALL
SELECT 'supheli_fiyat', kaynak, pazar_no || ' ' || urun || ' ' || ay || ' ' || fiyat FROM temiz.fiyat WHERE supheli LIKE 'aynı ayın%' UNION ALL
SELECT 'iki_sutun', 'FEWS NET fiyat', pazar_no || ' ' || urun || ' ' || ay || ' ' || satis_birimi FROM temiz.fiyat WHERE supheli LIKE 'birim,%' UNION ALL
SELECT 'iki_sutun', 'FEWS NET açlık', fnid || ' ' || value || ' ' || coalesce(description, 'boş') FROM ham.fews_aclik
  WHERE value IS NOT NULL AND value::numeric NOT IN (88, 99) AND (CASE value::numeric WHEN 1 THEN 'Minimal' WHEN 2 THEN 'Stressed' WHEN 3 THEN 'Crisis' WHEN 4 THEN 'Emergency' WHEN 5 THEN 'Famine' END) IS DISTINCT FROM split_part(description, ' &', 1) UNION ALL
SELECT 'iki_sutun', 'FEWS NET sınır', b.fnid FROM ham.fews_bolge b JOIN ham.fews_aclik a USING (fnid, scenario, reporting_date) WHERE b.unit_type LIKE 'fsc%' AND a.value::numeric <> b.value::numeric UNION ALL
SELECT 'iki_sutun', 'IPC', alan || ' ' || donem || ' ' || baslangic FROM temiz.ipc WHERE abs(d3 + d4 + d5 - d3_ustu) > 1 UNION ALL
SELECT 'iki_sutun', 'WPdx', row_id FROM ham.wpdx WHERE clean_country_id IS DISTINCT FROM ulke UNION ALL
SELECT 'tarih_sirasi', 'FEWS NET açlık', birim_no FROM temiz.aclik WHERE bitis < baslangic UNION ALL
SELECT 'tarih_sirasi', 'IPC', alan FROM temiz.ipc WHERE bitis < baslangic UNION ALL
SELECT 'olmaz_deger', 'iklim', ilce_no || ' ' || ay FROM temiz.iklim WHERE abs(spei3) >= 8 OR abs(spei12) >= 8 OR yagis_mm < 0 OR toprak_nemi NOT BETWEEN 0 AND 1 OR sicaklik_c NOT BETWEEN -20 AND 60 UNION ALL
SELECT DISTINCT 'sinirsiz_ilce', 'iklim', i.ilce_no FROM temiz.iklim i WHERE NOT EXISTS (SELECT 1 FROM ham.iklim_sinir s WHERE s."shapeID" = i.ilce_no) UNION ALL
SELECT 'bos_kaynak', 'hepsi', kod FROM temiz.ulke u WHERE NOT EXISTS (SELECT 1 FROM temiz.bolge b WHERE b.ulke = u.kod) OR NOT EXISTS (SELECT 1 FROM temiz.aclik a WHERE a.ulke = u.kod AND tur = 'gözlem') OR EXISTS (SELECT 1 FROM ham.iklim) AND NOT EXISTS (SELECT 1 FROM temiz.iklim i WHERE i.ulke = u.kod);

-- Uzaklık yalnız sınırın dışına düşen noktalar için hesaplanır.
INSERT INTO temiz.ihlal
SELECT 'ulke_disi_konum', k.kaynak, k.no || ' ' || round(k.km) || ' km' FROM (
  SELECT DISTINCT kaynak, nokta no, temiz.sinira_km(konum_ham, ulke) km FROM temiz.su_kaydi WHERE konum_ham IS NOT NULL AND bolge_no IS NULL UNION ALL
  SELECT kaynak, pazar_no, temiz.sinira_km(konum, ulke) FROM temiz.pazar WHERE konum IS NOT NULL AND bolge_no IS NULL) k
LEFT JOIN temiz.konum_siniri s USING (kaynak) WHERE k.km > coalesce(s.km, (SELECT km FROM temiz.konum_siniri WHERE kaynak = 'varsayilan'));

INSERT INTO temiz.test_sonucu (test, kaynak, bulunan, izinli, aciklama, ornek)
SELECT t.test, t.kaynak, count(i.test), coalesce(b.adet, 0), t.aciklama, min(i.ornek) FROM temiz.test t LEFT JOIN temiz.ihlal i USING (test, kaynak) LEFT JOIN temiz.bilinen b USING (test, kaynak) GROUP BY t.test, t.kaynak, b.adet, t.aciklama;
