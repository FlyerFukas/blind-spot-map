-- Bütün su kayıtları girdikten sonra: geçerli tarih, toplu kayıt, bölge, iki kaynakta ortak nokta.
ANALYZE temiz.su_kaydi;

-- Geçerli tarih: gelecek tarih ve toplu aktarım günü "tarihi bilinmiyor" olur, kayıt silinmez.
UPDATE temiz.su_kaydi s SET
  tarih = CASE WHEN s.tarih_ham > a.olcu_gunu OR s.tarih_ham = (a.toplu_gun ->> s.kaynak)::date THEN NULL ELSE s.tarih_ham END,
  not_ = CASE WHEN s.tarih_ham > a.olcu_gunu THEN 'gelecek tarihli' WHEN s.tarih_ham = (a.toplu_gun ->> s.kaynak)::date THEN 'toplu aktarım günü' WHEN s.tarih_ham IS NULL THEN 'tarihi boş' END,
  konum = coalesce(s.konum, s.konum_ham)      -- izleme kaynağı kuyunun yerini kendisi yazmış olabilir
FROM temiz.ayar a;
-- Toplu kayıt: aynı dakikada değiştirilmiş toplu_en_az ve daha çok nokta tek tek gezilmiş olamaz. Sayılmaya devam eder, işaret taşır, "toplu hariç" ayrıca sorulabilir.
WITH g AS (SELECT ulke, kaynak, dakika FROM temiz.su_kaydi, temiz.ayar a WHERE dakika IS NOT NULL GROUP BY ulke, kaynak, dakika, a.toplu_en_az HAVING count(*) >= a.toplu_en_az)
UPDATE temiz.su_kaydi s SET toplu = true FROM g WHERE (g.ulke, g.kaynak, g.dakika) = (s.ulke, s.kaynak, s.dakika);
ANALYZE temiz.su_kaydi;
UPDATE temiz.su_kaydi SET bolge_no = temiz.bolge_bul(konum, ulke);

-- Başka bir kaynakta da 100 metre içinde kaydı olan nokta. İki kaynağın sayısı toplanırken bir kez sayılsın diye işaretlenir, öncelik ayardaki su_oncelik.
UPDATE temiz.su_kaydi s SET ortak = true FROM temiz.ayar a
WHERE s.kaynak <> 'WPdx' AND EXISTS (SELECT 1 FROM temiz.su_kaydi w WHERE w.ulke = s.ulke AND ST_DWithin(w.konum, s.konum, 0.00095) AND ST_DWithin(w.konum::geography, s.konum::geography, 100)
  AND array_position(a.su_oncelik, w.kaynak) < array_position(a.su_oncelik, s.kaynak) OFFSET 0);   -- OFFSET 0: her nokta için konum dizinine bakılsın, tablo tablo çarpılmasın
