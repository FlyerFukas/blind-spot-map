-- Su kayıtları. Kural kaynak başına ayrı. Bölge isimle değil konumla bulunur (3b_su_ortak.sql).

-- WPdx: su var mı sorusunun cevabı status_id. status_clean kullanılmaz (boş duruma "çalışmıyor" yazıyor). Olası kopya silinmez, işaretlenir.
INSERT INTO temiz.su_kaydi (kaynak, ulke, kayit_no, nokta, tarih_ham, durum, kurum, izin, olasi_kopya, konum_ham)
SELECT 'WPdx', ulke, row_id, row_id, report_date::timestamp::date, temiz.cevir(status_id, '{"Yes": "su var", "No": "su yok", "Unknown": "bilinmiyor"}', 'WPdx durumu')::temiz.durum, source, izin::temiz.izin,
  coalesce(is_duplicate::boolean, false), ST_SetSRID(ST_MakePoint(lon_deg::temiz.sayi, lat_deg::temiz.sayi), 4326) FROM ham.wpdx;

-- GRID3: durum ve kurum sütunu yok.
INSERT INTO temiz.su_kaydi (kaynak, ulke, kayit_no, nokta, tarih_ham, kurum, izin, olasi_kopya, konum_ham)
SELECT 'GRID3', ulke, "FID", "FID", to_timestamp("timestamp"::double precision / 1000)::date, 'GRID3', izin::temiz.izin, false, ST_SetSRID(ST_MakePoint(x::temiz.sayi, y::temiz.sayi), 4326) FROM ham.grid3;
