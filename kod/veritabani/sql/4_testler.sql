-- Hazır katmanın testleri. Ajanın gördüğü görünümler, temiz katmandan yeniden hesaplanan değerle karşılaştırılır. Kural 7_testler.sql ile aynı: ihlal varsa kurulum durur.
-- Burada "bilinen" kusur yoktur, bir tek ihlal bile kurulumu durdurur.
INSERT INTO temiz.test VALUES
('h_gorunum', 'hazir', 'Beklenen 12 görünümden biri eksik, fazla ya da boş'),
('h_aciklama', 'hazir', 'Türkçe açıklaması olmayan görünüm ya da sütun'),
('h_bolge_sayisi', 'bolge_ozet', 'Bölge özeti temiz katmandaki bölgelerle bire bir değil'),
('h_dort_satir', 'veri_durumu', 'Bölgenin dört konudan birer satırı yok'),
('h_hal_ayni', 'veri_durumu', 'Bölge özetindeki hal ile veri durumundaki hal ayrı ya da neden boş, yarım'),
('h_yok_bos', 'hazir', '"yok" denen yerde değer var, değer olmayan yerde "yok" yazmıyor ya da yokluk sıfırla yazılmış'),
('h_gozlem_ayi', 'açlık', 'Gözlem ayı boş, satırda yazmıyor ya da ülkenin en yeni gözlemi değil'),
('h_aclik_duzeyi', 'açlık', 'Bölge özetindeki düzey o ayın gözlemiyle aynı değil ya da kriz işareti yanlış'),
('h_su_yasi', 'su', 'Su kaydının tarihi ya da yaşı temiz katmandan hesaplananla aynı değil'),
('h_fiyat_yasi', 'fiyat', 'Fiyatın hali yaşıyla tutmuyor ya da yok sınırından eski fiyat gösteriliyor'),
('h_fiyat_uzaklik', 'fiyat', 'Pazar uzaklık sınırının dışında ya da yazılan uzaklık yanlış'),
('h_fiyat_deger', 'fiyat', 'Bölgeye yazılan fiyat pazarın o aydaki fiyatı değil'),
('h_fiyat_kacti', 'fiyat', 'Sınır içinde geçerli fiyat varken "yok" yazılmış ya da eski fiyatın ayı söylenmemiş'),
('h_pazar_notu', 'fiyat', 'Uzaklık sınırının zayıf olduğu ülkede bu not fiyat satırında yok'),
('h_kuraklik', 'kuraklık', 'Bölgedeki kuraklık değeri aylık tablonun en yeni ayıyla aynı değil ya da hali yaşıyla tutmuyor'),
('h_nufus', 'nüfus', 'Bölgenin nüfus satırı yok, yılı boş ya da ham tablodaki değerle aynı değil'),
('h_kaynak', 'kaynak_durumu', 'Dosyası indirilmiş ya da "yok" denmiş kaynağın satırı yok'),
('h_veri_uyarisi', 'veri_uyarisi', 'Uyarının alanı eksik ya da bozuk, ya da temiz katman testinin bulduğu kusurun uyarısı yok'),
('h_yetki', 'kornokta_ajan', 'Ajanın hazir görünümlerini okumaktan başka bir yetkisi var ya da birini okuyamıyor');

INSERT INTO temiz.ihlal
WITH beklenen(ad) AS (SELECT unnest('{bolge_ozet,veri_durumu,su_kaydi,pazar_fiyati,su_fiyati,kuraklik_aylik,ilce_kuraklik,ipc_aclik,kaynak_durumu,aktarma,veri_uyarisi,sozluk}'::text[])), var AS (SELECT c.relname::text ad FROM pg_class c WHERE c.relnamespace = 'hazir'::regnamespace AND c.relkind NOT IN ('i', 'S', 'c'))
SELECT 'h_gorunum', 'hazir', coalesce(b.ad || ' eksik', v.ad || ' fazla') FROM beklenen b FULL JOIN var v USING (ad) WHERE b.ad IS NULL OR v.ad IS NULL UNION ALL
SELECT 'h_aciklama', 'hazir', gorunum || coalesce('.' || sutun, '') FROM hazir.sozluk WHERE length(coalesce(btrim(aciklama), '')) < 4;
DO $$ DECLARE g text; dolu boolean; BEGIN
  FOR g IN SELECT relname FROM pg_class WHERE relnamespace = 'hazir'::regnamespace AND relkind = 'v' LOOP
    -- Açık depoda su fiyatının ve iklimin dosyası yoktur, görünümleri boş kalır. Eksik dosyayı yukle.py yakalar.
    CONTINUE WHEN g = 'su_fiyati' AND NOT EXISTS (SELECT 1 FROM temiz.kuyu_fiyati) OR g IN ('kuraklik_aylik', 'ilce_kuraklik') AND NOT EXISTS (SELECT 1 FROM ham.iklim);
    EXECUTE format('SELECT EXISTS (SELECT 1 FROM hazir.%I)', g) INTO dolu; IF NOT dolu THEN INSERT INTO temiz.ihlal VALUES ('h_gorunum', 'hazir', g || ' boş'); END IF; END LOOP; END $$;

INSERT INTO temiz.ihlal
SELECT 'h_bolge_sayisi', 'bolge_ozet', coalesce(b.bolge_no, o.bolge_no) FROM temiz.bolge b FULL JOIN (SELECT bolge_no, count(*) n FROM hazir.bolge_ozet GROUP BY 1) o USING (bolge_no) WHERE b.bolge_no IS NULL OR o.n IS DISTINCT FROM 1 UNION ALL
SELECT 'h_dort_satir', 'veri_durumu', b.bolge_no || ' ' || coalesce(v.konular, 'hiç satır yok') FROM temiz.bolge b LEFT JOIN (SELECT bolge_no, string_agg(konu, ',' ORDER BY konu COLLATE "C") konular FROM hazir.veri_durumu GROUP BY 1) v USING (bolge_no)
  WHERE v.konular IS DISTINCT FROM (SELECT string_agg(k, ',' ORDER BY k COLLATE "C") FROM unnest('{açlık,su,fiyat,kuraklık}'::text[]) k) UNION ALL
SELECT 'h_hal_ayni', 'veri_durumu', v.bolge_no || ' ' || v.konu FROM hazir.veri_durumu v LEFT JOIN hazir.bolge_ozet o USING (bolge_no)
  WHERE coalesce(btrim(v.neden), '') = '' OR v.neden ~ '  |\( |\(\)' OR v.hal IS DISTINCT FROM CASE v.konu WHEN 'açlık' THEN o.aclik_hali WHEN 'su' THEN o.su_hali WHEN 'fiyat' THEN o.fiyat_hali ELSE o.kuraklik_hali END;

-- "yok" sıfır değildir: hal yok ise değer boş, değer boş ise hal yok.
INSERT INTO temiz.ihlal SELECT 'h_yok_bos', 'hazir', y FROM (
SELECT bolge_no || ' açlık' y FROM hazir.bolge_ozet WHERE (aclik_hali = 'yok') <> (aclik_duzeyi IS NULL) OR aclik_duzeyi NOT BETWEEN 1 AND 5 UNION ALL
SELECT bolge_no || ' su' FROM hazir.bolge_ozet WHERE (su_hali = 'yok') <> (su_nokta_sayisi IS NULL) OR su_nokta_sayisi <= 0 OR su_kurum_sayisi <= 0 OR su_hali = 'yok' AND su_son_tarih IS NOT NULL UNION ALL
SELECT bolge_no || ' fiyat' FROM hazir.bolge_ozet WHERE (fiyat_hali = 'yok') <> (fiyat_kg IS NULL) OR fiyat_kg <= 0 OR (fiyat_kg IS NULL) <> (fiyat_ayi IS NULL) OR fiyat_kg IS NULL AND num_nonnulls(fiyat_yillik_degisim, fiyat_pazari, fiyat_pazar_km, fiyat_urunu, fiyat_yasi_ay) > 0 UNION ALL
SELECT bolge_no || ' kuraklık' FROM hazir.bolge_ozet WHERE (kuraklik_hali = 'yok') <> (spei3 IS NULL) OR (spei3 IS NULL) <> (kuraklik_ayi IS NULL) UNION ALL
SELECT bolge_no || ' ' || konu || ' durum' FROM hazir.veri_durumu WHERE hal = 'yok' AND num_nonnulls(tarih, kurum_sayisi) > 0 OR kurum_sayisi <= 0 OR hal <> 'yok' AND son_bilinen_tarih IS NOT NULL UNION ALL
SELECT bolge_no || ' ' || kaynak FROM hazir.su_kaydi WHERE (su_yasi = 'yok') <> (kayit_sayisi IS NULL) OR kayit_sayisi <= 0 OR su_yasi = 'yok' AND num_nonnulls(nokta_sayisi, en_yeni_tarih, su_var_yazan, su_yok_yazan, toplu_kayit, tarihsiz_kayit, ortak_nokta) > 0 UNION ALL
SELECT pazar || ' ' || urun FROM hazir.pazar_fiyati WHERE (hal = 'yok') <> (fiyat IS NULL) OR fiyat < 0 OR hal = 'yok' AND num_nonnulls(ay, gecen_yil_fiyati, yillik_degisim) > 0 OR son_fiyat_ayi IS NULL UNION ALL
SELECT ulke || ' su fiyatı' FROM hazir.su_fiyati WHERE (hal = 'yok') <> (fiyat_dolar_200l IS NULL) OR fiyat_dolar_200l <= 0 OR kiyaslanan_kuyu IS NULL AND num_nonnulls(ceyreklik_degisim, artan_kuyu, azalan_kuyu) > 0 UNION ALL
SELECT ulke || ' ' || kaynak FROM hazir.kaynak_durumu WHERE (hal = 'yok') <> (kayit_sayisi IS NULL) OR kayit_sayisi <= 0 UNION ALL
SELECT bolge_no || ' aylık kuraklık' FROM hazir.kuraklik_aylik WHERE (hal = 'yok') <> (coalesce(spei3, spei12) IS NULL) UNION ALL
SELECT ilce_kodu || ' ilçe kuraklığı' FROM hazir.ilce_kuraklik WHERE (hal = 'yok') <> (coalesce(spei3, spei12) IS NULL) UNION ALL
SELECT ulke || ' IPC' FROM hazir.ipc_aclik WHERE (hal = 'yok') <> (alan IS NULL)) x;

-- Açlık
INSERT INTO temiz.ihlal
SELECT 'h_gozlem_ayi', 'açlık', v.bolge_no || ' ' || coalesce(o.gozlem_ayi::text, 'boş') FROM hazir.veri_durumu v JOIN hazir.bolge_ozet o USING (bolge_no) JOIN temiz.bolge b USING (bolge_no), temiz.ayar a
  WHERE v.konu = 'açlık' AND (o.gozlem_ayi IS NULL OR v.tarih IS DISTINCT FROM o.gozlem_ayi OR strpos(v.neden, to_char(o.gozlem_ayi, 'YYYY-MM')) = 0
    OR a.aclik_en_yeni AND (v.hal = 'taze') <> (o.gozlem_ayi = (SELECT max(g.rapor_ayi) FROM temiz.aclik g WHERE g.ulke = b.ulke AND g.tur = 'gözlem' AND NOT g.kamp)) AND o.tahmin_duzeyi IS NULL) UNION ALL
SELECT 'h_aclik_duzeyi', 'açlık', o.bolge_no || ' ' || o.aclik_duzeyi FROM hazir.bolge_ozet o, temiz.ayar a
  WHERE NOT EXISTS (SELECT 1 FROM temiz.aclik g WHERE g.birim_no = o.bolge_no AND g.tur = 'gözlem' AND g.rapor_ayi = o.gozlem_ayi AND g.duzey = o.aclik_duzeyi AND g.yardim_dahil = o.yardim_dahil) OR o.krizde IS DISTINCT FROM (o.aclik_duzeyi >= a.kriz_duzey AND NOT o.yardim_dahil);

-- Su: tarih ve yaş kayıtlardan yeniden hesaplanır
INSERT INTO temiz.ihlal
SELECT 'h_su_yasi', 'su', o.bolge_no || ' ' || coalesce(o.su_son_tarih::text, 'boş') || ' ' || o.su_yasi FROM hazir.bolge_ozet o CROSS JOIN temiz.ayar a LEFT JOIN (SELECT bolge_no, count(*) n, max(tarih) son FROM temiz.su_kaydi WHERE bolge_no IS NOT NULL GROUP BY 1) s USING (bolge_no)
  WHERE o.su_son_tarih IS DISTINCT FROM s.son OR o.su_son_tarih > a.olcu_gunu OR o.su_yasi IS DISTINCT FROM CASE WHEN s.n IS NULL THEN 'yok' WHEN s.son IS NULL THEN 'tarihsiz' WHEN s.son >= a.olcu_gunu - make_interval(years => a.su_yil) THEN '0-3 yıl' WHEN s.son >= a.olcu_gunu - make_interval(years => a.su_eski_yil) THEN '3-5 yıl' ELSE '5+ yıl' END
    OR o.su_hali = 'taze' AND o.su_yasi <> '0-3 yıl' OR o.su_hali = 'eski' AND o.su_yasi IN ('0-3 yıl', 'yok') UNION ALL
SELECT 'h_su_yasi', 'su', s.bolge_no || ' ' || s.kaynak FROM hazir.su_kaydi s LEFT JOIN (SELECT bolge_no, kaynak, count(*) n, max(tarih) son FROM temiz.su_kaydi WHERE bolge_no IS NOT NULL GROUP BY 1, 2) t USING (bolge_no, kaynak) WHERE (s.kayit_sayisi, s.en_yeni_tarih) IS DISTINCT FROM (t.n::int, t.son);

-- Fiyat: yaş ay farkıyla, uzaklık bölgenin ortasından, değer pazarın kendi satırından
INSERT INTO temiz.ihlal
SELECT 'h_fiyat_yasi', 'fiyat', x.ad || ' ' || x.ay || ' ' || x.hal FROM (SELECT bolge_no ad, fiyat_ayi ay, fiyat_hali hal FROM hazir.bolge_ozet UNION ALL SELECT pazar || ' ' || urun, ay, hal FROM hazir.pazar_fiyati) x, temiz.ayar a,
  LATERAL (SELECT (extract(year FROM a.olcu_gunu) - extract(year FROM x.ay)) * 12 + extract(month FROM a.olcu_gunu) - extract(month FROM x.ay) yas) y
  WHERE x.ay IS NOT NULL AND (y.yas < 0 OR y.yas > a.fiyat_yok_ay OR x.hal IN ('taze', 'çelişkili') AND y.yas > a.fiyat_ay OR x.hal = 'eski' AND y.yas <= a.fiyat_ay OR x.hal = 'yok');
CREATE TEMP TABLE orta ON COMMIT DROP AS SELECT bolge_no, ulke, ST_PointOnSurface(geom)::geography g FROM temiz.bolge;
CREATE TEMP TABLE pazar_grup ON COMMIT DROP AS SELECT p.ulke, p.pazar_no, p.konum::geography g, max(k.ay) son FROM temiz.fiyat_kiyas k JOIN temiz.urun_esi e USING (kaynak, urun) JOIN temiz.pazar p USING (pazar_no) JOIN temiz.temel_urun t ON (t.ulke, t.grup) = (p.ulke, e.grup)
  WHERE k.tur = 'perakende' AND k.birim = 'kg' AND p.konum IS NOT NULL GROUP BY 1, 2, 3;
INSERT INTO temiz.ihlal
SELECT 'h_fiyat_uzaklik', 'fiyat', o.bolge_no || ' ' || o.fiyat_pazari || ' ' || o.fiyat_pazar_km FROM hazir.bolge_ozet o JOIN orta r USING (bolge_no), temiz.ayar a
  WHERE o.fiyat_kg IS NOT NULL AND (o.fiyat_pazar_km IS NULL OR o.fiyat_pazar_km > a.pazar_km OR NOT EXISTS (SELECT 1 FROM temiz.pazar p WHERE p.ad = o.fiyat_pazari AND p.ulke = r.ulke AND p.kaynak = o.fiyat_kaynagi AND abs(ST_Distance(p.konum::geography, r.g) / 1000 - o.fiyat_pazar_km) < 0.1)) UNION ALL
SELECT 'h_fiyat_deger', 'fiyat', o.bolge_no || ' ' || o.fiyat_kg FROM hazir.bolge_ozet o WHERE o.fiyat_kg IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM hazir.pazar_fiyati p WHERE p.ulke = o.ulke AND p.pazar = o.fiyat_pazari AND p.kaynak = o.fiyat_kaynagi AND p.urun_grubu = o.fiyat_urunu AND p.tur = 'perakende' AND p.birim = 'kg' AND p.ay = o.fiyat_ayi AND p.fiyat = o.fiyat_kg AND p.yillik_degisim IS NOT DISTINCT FROM o.fiyat_yillik_degisim) UNION ALL
SELECT 'h_fiyat_kacti', 'fiyat', o.bolge_no FROM hazir.bolge_ozet o JOIN orta r USING (bolge_no) CROSS JOIN temiz.ayar a CROSS JOIN LATERAL (SELECT max(g.son) son FROM pazar_grup g WHERE g.ulke = r.ulke AND ST_DWithin(g.g, r.g, a.pazar_km * 1000)) s JOIN hazir.veri_durumu v ON v.bolge_no = o.bolge_no AND v.konu = 'fiyat'
  WHERE o.fiyat_hali = 'yok' AND (s.son >= date_trunc('month', a.olcu_gunu::timestamp) - make_interval(months => a.fiyat_yok_ay) OR o.fiyat_son_bilinen_ay IS DISTINCT FROM s.son OR v.son_bilinen_tarih IS DISTINCT FROM s.son OR s.son IS NOT NULL AND strpos(v.neden, to_char(s.son, 'YYYY-MM')) = 0) UNION ALL
SELECT 'h_pazar_notu', 'fiyat', x.ad FROM (SELECT ulke, bolge_no ad, fiyat_notu n FROM hazir.bolge_ozet UNION ALL SELECT ulke, bolge_no || ' durum', neden FROM hazir.veri_durumu WHERE konu = 'fiyat' UNION ALL SELECT ulke, pazar, neden FROM hazir.pazar_fiyati UNION ALL SELECT ulke, bolge_no || ' aktarma', uyari FROM hazir.aktarma WHERE konu = 'fiyat') x JOIN temiz.ulke u ON u.ad = x.ulke
  WHERE u.pazar_notu IS NOT NULL AND strpos(coalesce(x.n, ''), u.pazar_notu) = 0;

-- Kuraklık ve kaynaklar
INSERT INTO temiz.ihlal
SELECT 'h_kuraklik', 'kuraklık', o.bolge_no FROM hazir.bolge_ozet o CROSS JOIN temiz.ayar a LEFT JOIN LATERAL (SELECT ay, spei3 FROM hazir.kuraklik_aylik k WHERE k.bolge_no = o.bolge_no AND k.spei3 IS NOT NULL ORDER BY ay DESC LIMIT 1) k ON true
  WHERE (o.kuraklik_ayi, o.spei3) IS DISTINCT FROM (k.ay, k.spei3) OR k.ay IS NOT NULL AND (o.kuraklik_hali = 'taze') <> (k.ay >= date_trunc('month', a.olcu_gunu::timestamp) - make_interval(months => a.kuraklik_ay)) UNION ALL
SELECT 'h_kaynak', 'kaynak_durumu', u.kod || ' ' || x.kaynak FROM temiz.ulke u CROSS JOIN LATERAL (SELECT DISTINCT kaynak FROM temiz.su_kaydi s WHERE s.ulke = u.kod UNION SELECT 'FEWS NET' UNION SELECT 'IPC' UNION SELECT 'WPdx' UNION SELECT 'WFP' UNION SELECT 'Kağıttaki Orman iklim' WHERE EXISTS (SELECT 1 FROM ham.iklim)) x WHERE NOT EXISTS (SELECT 1 FROM hazir.kaynak_durumu k WHERE k.ulke_kodu = u.kod AND k.kaynak = x.kaynak);

INSERT INTO temiz.ihlal
SELECT 'h_nufus', 'nüfus', o.bolge_no || ' ' || coalesce(o.nufus::text, 'boş') FROM hazir.bolge_ozet o LEFT JOIN ham.nufus h ON h.fnid = o.bolge_no
  WHERE h.fnid IS NULL OR o.nufus_yili IS DISTINCT FROM h.yil::int OR o.nufus_guvensiz IS DISTINCT FROM (h.alan_km2::numeric < (SELECT nufus_kucuk_km2 FROM temiz.ayar)) OR (o.nufus IS NULL) <> (h.nufus IS NULL) OR (o.nufus = 0) <> (h.nufus::numeric = 0) OR abs(o.nufus - h.nufus::numeric) > 1;

-- Uyarılar: her satır tam olmalı ve 7_testler.sql'in bulduğu (bilinen olduğu için geçen) her kusurun kaynağında uyarı durmalı
INSERT INTO temiz.ihlal
SELECT 'h_veri_uyarisi', 'veri_uyarisi', concat_ws(' ', ulke, konu, uyari_turu, left(aciklama, 60)) FROM hazir.veri_uyarisi WHERE num_nulls(ulke, ulke_kodu, konu, kaynak, uyari_turu, aciklama, satir_sayisi) > 0 OR satir_sayisi <= 0 OR length(aciklama) < 20 OR aciklama ~ '%s|\(\)|  |[–—]' UNION ALL
SELECT 'h_veri_uyarisi', 'veri_uyarisi', i.test || ' ' || i.kaynak || ' uyarısı yok' FROM (SELECT DISTINCT test, kaynak FROM temiz.ihlal WHERE test NOT LIKE 'h\_%' AND test <> 'bos_kaynak') i
  WHERE NOT EXISTS (SELECT 1 FROM hazir_tablo.veri_uyarisi v WHERE v.kaynak = CASE WHEN i.kaynak LIKE 'FEWS NET%' THEN 'FEWS NET' WHEN i.kaynak = 'iklim' THEN 'Kağıttaki Orman iklim' ELSE i.kaynak END
    AND v.tur = ANY (CASE i.test WHEN 'gelecek_tarih' THEN '{gelecek tarih}' WHEN 'ulke_disi_konum' THEN '{ülke dışı konum}' WHEN 'konumsuz' THEN '{boş konum}' WHEN 'supheli_fiyat' THEN '{fiyat sıçraması}' WHEN 'iki_sutun' THEN '{birim tutarsızlığı,çelişen değer,geçersiz kod}' WHEN 'tarih_sirasi' THEN '{dönem uyumsuzluğu}' WHEN 'sinirsiz_ilce' THEN '{geçersiz kod}' ELSE '{olmayacak değer}' END::text[]));

-- Yetki: ajanın veritabanındaki bütün izinleri tek tek sayılır, sonra ajan kimliğiyle her görünüm gerçekten okunur.
-- Kurulum oturumunun kendi geçici şeması sayılmaz: PostgreSQL onu o oturumda herkese açık gösterir, oturum kapanınca kalkar.
INSERT INTO temiz.ihlal SELECT 'h_yetki', 'kornokta_ajan', y FROM (
SELECT format('%s.%s üzerinde %s', n.nspname, c.relname, h) y FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace CROSS JOIN unnest('{SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN}'::text[]) h
  WHERE c.relkind IN ('r', 'v', 'm', 'f', 'p') AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname !~ '^pg_(toast|temp)' AND NOT (n.nspname = 'hazir' AND h = 'SELECT') AND (has_table_privilege('kornokta_ajan', c.oid, h) OR h IN ('SELECT', 'INSERT', 'UPDATE', 'REFERENCES') AND has_any_column_privilege('kornokta_ajan', c.oid, h)) UNION ALL
SELECT 'hazir.' || relname || ' okunamıyor' FROM pg_class WHERE relnamespace = 'hazir'::regnamespace AND relkind = 'v' AND NOT has_table_privilege('kornokta_ajan', oid, 'SELECT') UNION ALL
SELECT format('%s şemasında %s', n.nspname, h) FROM pg_namespace n CROSS JOIN unnest('{USAGE,CREATE}'::text[]) h WHERE n.oid <> pg_my_temp_schema() AND has_schema_privilege('kornokta_ajan', n.oid, h) AND NOT (n.nspname IN ('hazir', 'pg_catalog', 'information_schema') AND h = 'USAGE') UNION ALL
SELECT format('%s işlevi', p.oid::regprocedure) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE has_function_privilege('kornokta_ajan', p.oid, 'EXECUTE') AND (n.nspname NOT IN ('pg_catalog', 'information_schema') OR p.proname ~ '^(lo_|loread$|lowrite$)') UNION ALL
SELECT format('%s dili', lanname) FROM pg_language WHERE lanpltrusted AND has_language_privilege('kornokta_ajan', oid, 'USAGE') UNION ALL
SELECT format('bu veritabanında %s', h) FROM unnest('{CREATE,TEMPORARY}'::text[]) h WHERE has_database_privilege('kornokta_ajan', current_database(), h) UNION ALL
SELECT 'bu veritabanına bağlanamıyor' WHERE NOT has_database_privilege('kornokta_ajan', current_database(), 'CONNECT') UNION ALL
SELECT format('%s veritabanı herkese açık', datname) FROM pg_database d WHERE datallowconn AND EXISTS (SELECT 1 FROM aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) x WHERE x.grantee = 0) UNION ALL
SELECT 'rol ayrıcalığı' FROM pg_roles WHERE rolname = 'kornokta_ajan' AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls) UNION ALL
SELECT 'üyelik: ' || roleid::regrole FROM pg_auth_members WHERE member = 'kornokta_ajan'::regrole UNION ALL
SELECT 'sahibi olduğu nesne' FROM pg_shdepend WHERE refclassid = 'pg_authid'::regclass AND refobjid = 'kornokta_ajan'::regrole AND deptype = 'o') x;
DO $$ DECLARE g text; hata text; BEGIN
  FOR g IN SELECT relname FROM pg_class WHERE relnamespace = 'hazir'::regnamespace AND relkind = 'v' ORDER BY 1 LOOP
    hata := NULL;
    BEGIN SET LOCAL ROLE kornokta_ajan; EXECUTE format('SELECT count(*) FROM (SELECT * FROM hazir.%I LIMIT 5) x', g); RESET ROLE; EXCEPTION WHEN OTHERS THEN hata := SQLERRM; END;
    RESET ROLE; IF hata IS NOT NULL THEN INSERT INTO temiz.ihlal VALUES ('h_yetki', 'kornokta_ajan', 'hazir.' || g || ': ' || hata); END IF;
  END LOOP; END $$;

INSERT INTO temiz.test_sonucu (test, kaynak, bulunan, izinli, aciklama, ornek)
SELECT t.test, t.kaynak, count(i.test), 0, t.aciklama, min(i.ornek) FROM temiz.test t LEFT JOIN temiz.ihlal i USING (test, kaynak) WHERE t.test LIKE 'h\_%' GROUP BY t.test, t.kaynak, t.aciklama;
