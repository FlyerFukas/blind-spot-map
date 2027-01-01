-- Bölge başına nüfus: GHS-POP ızgarası, kod/temizle/nufus.py bölge sınırına göre topladı. Boş değer "bilinmiyor" demektir ve boş kalır, 0 yalnız ızgarada yaşayan görünmüyorsa yazar.
-- Yarım kişiden az ama sıfır olmayan değer 1 olur (nufus.py'deki tam() ile aynı kural), harita ve veritabanı aynı sayıyı taşır.
CREATE TABLE temiz.nufus (bolge_no text PRIMARY KEY REFERENCES temiz.bolge, nufus bigint CHECK (nufus >= 0), yil int NOT NULL, guvensiz boolean NOT NULL, veri_payi temiz.sayi NOT NULL CHECK (veri_payi BETWEEN 0 AND 1), CHECK (nufus IS NOT NULL OR veri_payi = 0));
INSERT INTO temiz.nufus
SELECT fnid, CASE WHEN nufus::numeric = 0 THEN 0 ELSE greatest(1, floor(nufus::numeric + 0.5)) END::bigint, yil::int, alan_km2::numeric < nufus_kucuk_km2, veri_payi::temiz.sayi FROM temiz.ayar, ham.nufus JOIN temiz.bolge ON bolge_no = fnid;
