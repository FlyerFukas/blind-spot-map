"""Bölge başına kuraklık: son 12 ayın SPEI-12 değeri (eksi kurak, artı yağışlı).
python -X utf8 kod/temizle/kuraklik.py     veritabanından bölge tablosunu yazar: veri/acik/temiz/kuraklik/kuraklik_{KOD}.csv

Değer ilçe düzeyindedir (Kağıttaki Orman'ın Copernicus verisinden türettiği tablo), veritabanı onu alan payıyla FEWS NET bölgesine aktarır
(kod/temizle/sql/5_iklim.sql). Etiyopya'da 1.141 bölgeye yalnız 74 ilçe değeri düşer, yani orada ölçü kabadır.
Site üretilirken veritabanı gerekmez, yalnız buradaki tablolar okunur."""
import csv, hashlib, io, json, sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]; TABLO = KOK / "veri/acik/temiz/kuraklik"
SUTUN = ["fnid", "spei12", "ay", "ortusme"]

def oku(u):
    """{bölge: (değer ya da None, ay)}. Bölgenin yarısından azı iklim ilçeleriyle örtüşüyorsa değer boştur."""
    with open(TABLO / f"kuraklik_{u}.csv", encoding="utf-8", newline="") as f:
        return {r["fnid"]: (float(r["spei12"]) if r["spei12"] else None, r["ay"] or None) for r in csv.DictReader(f)}

def yaz():
    sys.path.insert(0, str(KOK / "kod/veritabani")); import kur
    TABLO.mkdir(parents=True, exist_ok=True)
    with kur.baglan() as b:
        for (u,) in b.execute("SELECT DISTINCT ulke FROM hazir_tablo.bolge_ozet ORDER BY 1").fetchall():
            s = b.execute("SELECT bolge_no, round(spei12::numeric, 4), to_char(iklim_ay, 'YYYY-MM'), round(iklim_pay::numeric, 2) FROM hazir_tablo.bolge_ozet WHERE ulke = %s ORDER BY 1", (u,)).fetchall()
            y = io.StringIO(newline=""); w = csv.writer(y, lineterminator="\n"); w.writerow(SUTUN); w.writerows([["" if x is None else x for x in r] for r in s]); veri = y.getvalue().encode()
            yol = TABLO / f"kuraklik_{u}.csv"; yol.write_bytes(veri)
            ham = json.loads((KOK / f"veri/acik/ham/iklim/spei12_{u}.csv.kunye.json").read_text(encoding="utf-8"))
            kunye = dict(dosya=yol.name, kaynak="SPEI-12, Copernicus verisinden", ulke=u, izin=ham["izin"], sinir="İlçe değeri geoBoundaries (CGAZ, ADM2) ilçelerinden FEWS NET bölgelerine alan payıyla aktarıldı. Sınır izni CC BY 4.0 ve ODbL, ülkeye göre değişir. Sınırın kendisi burada yok.",
                         satir=len(s), bos=sum(r[1] is None for r in s), sha256=hashlib.sha256(veri).hexdigest(), ham=dict(dosya=ham["dosya"], sha256=ham["sha256"], indirme_zamani=ham["indirme_zamani"]))
            yol.with_name(yol.name + ".kunye.json").write_text(json.dumps(kunye, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
            print(u, len(s), "bölge, boş", kunye["bos"])

if __name__ == "__main__": yaz()
