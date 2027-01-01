"""Bölge başına nüfus: GHS-POP ızgarasını FEWS NET bölge sınırlarına göre toplar, ülke başına bir tablo yazar (veri/acik/temiz/nufus/).
Çalıştır: python -X utf8 kod/temizle/nufus.py             eksik ya da eskimiş tablolar (uret.py ve kur.py bunu kendisi de çağırır)
          python -X utf8 kod/temizle/nufus.py --yeniden   hepsi
Izgara: python -X utf8 kod/indir/indir.py ghs_pop. Izgara yeniden örneklenmez, bölge sınırı ızgaranın koordinatına (Mollweide, eşit alanlı) çevrilir.
Tamamı bölgenin içinde olan 1 km hücresi olduğu gibi sayılır. Sınırın kestiği hücre aynı verinin 100 m ızgarasıyla sayılır (uzaktan okunur, internet ister), sınırın kestiği 100 m hücresi de alan payıyla. Izgaranın "veri yok" dediği hücre (deniz) toplama girmez. Bölgeye hiç değer düşmezse nüfus boş kalır, sıfır yazılmaz."""
import csv, hashlib, io, json, os, sys, tomllib
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
_oku = lambda ad: tomllib.loads((KOK / "ayar" / ad).read_text(encoding="utf-8"))
AYAR, ULKELER = _oku("kaynaklar.toml")["kaynak"]["ghs_pop"], list(_oku("ulkeler.toml"))
YIL, IZGARA = AYAR["yil"], KOK / AYAR["klasor"] / AYAR["adres"].rsplit("/", 1)[-1]
SINIR, TABLO = KOK / "veri/fews/ham", KOK / "veri/acik/temiz/nufus"
KUCUK_KM2, UZAK = AYAR["kucuk_km2"], "/vsicurl/" + AYAR["adres_100m"]
SUTUN = ["fnid", "nufus", "yil", "alan_km2", "veri_payi", "hucre"]
KURAL = 3            # hesap değişince artırılır, eski tablolar yeniden hesaplanır
KENAR_DERECE = 0.01  # sınırın düz kenarları çevrilmeden önce bu aralıkla noktalanır: uzun kenar Mollweide'de eğridir

kunye_yolu = lambda y: y.with_name(y.name + ".kunye.json")
ozet_kodu = lambda y: hashlib.sha256(y.read_bytes()).hexdigest()
kunye_oku = lambda y: json.loads(kunye_yolu(y).read_text(encoding="utf-8")) if kunye_yolu(y).exists() else {}


def bolgeler(u):
    """Haritadaki ve veritabanındaki bölgelerin aynısı: en yeni gözlem, kamplar ve düzeyi olmayanlar hariç. Bozuk çokgen onarılır."""
    import geopandas as gp
    f = gp.read_file(SINIR / f"fews_aclik_{u}.geojson").set_crs(4326, allow_override=True)
    f = f[f.geometry.notna() & (f.scenario == "CS") & f.unit_type.str.startswith("fsc") & f.value.isin([1, 2, 3, 4, 5])]
    f = f[f.reporting_date == f.reporting_date.max()].drop_duplicates("fnid").reset_index(drop=True)
    return f.set_geometry(f.geometry.make_valid())


def cevir(geometri, koordinat):
    """Sınırı noktalayıp ızgaranın koordinatına çevirir."""
    import shapely
    g = geometri.copy(); g[:] = shapely.segmentize(g.values, KENAR_DERECE); return g.to_crs(koordinat).make_valid()


def pencere(r, sinirlar):
    """Verilen dikdörtgene değen hücrelerin penceresi."""
    import numpy as np
    from rasterio.windows import Window
    t = r.transform; bati, guney, dogu, kuzey = sinirlar; s0, s1 = (int(np.floor((x - t.c) / t.a)) for x in (bati, dogu)); y0, y1 = (int(np.floor((y - t.f) / t.e)) for y in (kuzey, guney))
    s0, y0, s1, y1 = max(s0, 0), max(y0, 0), min(s1, r.width - 1), min(y1, r.height - 1); return Window(s0, y0, s1 - s0 + 1, y1 - y0 + 1)


def kutular(t, satir, sutun):
    """Penceredeki hücrelerin kareleri, (satir, sutun) dizisi. t pencerenin dönüşümü."""
    import numpy as np, shapely
    x, y = t.c + t.a * np.arange(sutun + 1), t.f + t.e * np.arange(satir + 1)
    return shapely.box(*np.broadcast_arrays(x[None, :-1], y[1:, None], x[None, 1:], y[:-1, None]))


def sinirda(ince, parca, yer, oran):
    """Sınırdaki 1 km hücrelerinin nüfusu, içlerindeki 100 m hücrelerinden. parca: hücrenin bölge içinde kalan kısmı, yer: hücrenin 1 km ızgarasındaki (satır, sütun) yeri."""
    import numpy as np, shapely
    from rasterio.windows import Window
    t, toplam, blok = ince.transform, 0.0, yer // 50   # 50 km'lik kümeler: uzaktan az sayıda pencere okunur
    for b in np.unique(blok, axis=0):
        k = np.flatnonzero((blok == b).all(axis=1)); y0, s0 = yer[k].min(axis=0); y1, s1 = yer[k].max(axis=0) + 1
        w = Window(s0 * oran, y0 * oran, (s1 - s0) * oran, (y1 - y0) * oran); a = ince.read(1, window=w); a = np.where(np.isfinite(a) & (a != ince.nodata) & (a > 0), a, 0)
        cocuk = a.reshape(y1 - y0, oran, s1 - s0, oran).swapaxes(1, 2)[yer[k][:, 0] - y0, yer[k][:, 1] - s0]; n, i, j = np.nonzero(cocuk)   # yalnız içinde insan olan 100 m hücreleri
        bati, kuzey = t.c + t.a * (yer[k][n, 1] * oran + j), t.f + t.e * (yer[k][n, 0] * oran + i)
        toplam += float((cocuk[n, i, j] * shapely.area(shapely.intersection(shapely.box(bati, kuzey + t.e, bati + t.a, kuzey), parca[k][n])) / abs(t.a * t.e)).sum())
    return toplam


def topla(r, ince, g):
    """Bir bölgenin toplamı: (nüfus ya da None, bölge alanının değeri olan payı, değen hücre sayısı). g ızgaranın koordinatında. ince verilmezse sınırdaki 1 km hücresi alan payıyla sayılır."""
    import numpy as np, shapely
    p = pencere(r, g.bounds); a = r.read(1, window=p); kutu = kutular(r.window_transform(p), *a.shape); alan = abs(r.transform.a * r.transform.e); shapely.prepare(g)
    ic = shapely.contains_properly(g, kutu); kenar = ~ic & shapely.intersects(g, kutu); parca = shapely.intersection(kutu[kenar], g); pay = ic.astype(float); pay[kenar] = shapely.area(parca) / alan
    var = np.isfinite(a) & (a != r.nodata) & (a >= 0) & (pay > 0)
    if not var.any(): return None, 0.0, int((pay > 0).sum())
    dolu = var[kenar] & (a[kenar] > 0); yer = np.argwhere(kenar)[dolu] + [p.row_off, p.col_off]
    n = a[ic & var].sum() + (sinirda(ince, parca[dolu], yer, round(r.transform.a / ince.transform.a)) if ince else (a[kenar] * pay[kenar])[dolu].sum())
    return float(n), float(pay[var].sum() / pay.sum()), int((pay > 0).sum())


def hesapla(u):
    import rasterio, shapely
    ham = kunye_oku(IZGARA)
    if not IZGARA.exists() or not ham: raise SystemExit(f"Nüfus ızgarası yok: {IZGARA.relative_to(KOK)}\nÖnce: python -X utf8 kod/indir/indir.py ghs_pop")
    if ozet_kodu(IZGARA) != ham["sha256"]: raise SystemExit(f"{IZGARA.name}: özet kodu künyesiyle tutmuyor, yeniden indirin")
    f = bolgeler(u)
    with rasterio.Env(GDAL_PAM_ENABLED="NO", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="3", GDAL_CACHEMAX=512), rasterio.open(IZGARA) as r:
        g = cevir(f.geometry, r.crs); alan = shapely.area(g.values) / 1e6
        try:
            with rasterio.open(UZAK) as ince:
                if (ince.crs, ince.nodata, ince.transform.a, ince.transform.c, ince.transform.f) != (r.crs, r.nodata, 100, r.transform.c, r.transform.f): raise SystemExit("100 m ızgara beklenen biçimde değil ya da 1 km ızgarayla hizalı değil")
                s = [(no, n, km2, pay, hucre) for no, x, km2 in zip(f.fnid, g, alan) for n, pay, hucre in [topla(r, ince, x)]]
        except rasterio.errors.RasterioError as e: raise SystemExit(f"100 m ızgara okunamadı, nüfus tablosu yazılmadı ({u}): {e}") from e
    y = io.StringIO(newline=""); w = csv.writer(y, lineterminator="\n"); w.writerow(SUTUN)
    w.writerows((no, "" if n is None else f"{n:.1f}", YIL, f"{km2:.2f}", f"{p:.4f}", h) for no, n, km2, p, h in s); b = y.getvalue().encode()
    sinir = SINIR / f"fews_aclik_{u}.geojson"; yol = TABLO / f"nufus_{u}.csv"
    k = dict(dosya=yol.name, kaynak=AYAR["ad"], ulke=u, yil=YIL, izin=AYAR["izin"], sha256=hashlib.sha256(b).hexdigest(), satir=len(s), bilinmeyen=sum(x[1] is None for x in s), indirme_zamani=ham["indirme_zamani"], kural=KURAL,
             izgara=dict(dosya=IZGARA.relative_to(KOK).as_posix(), sha256=ham["sha256"]), izgara_100m=dict(adres=AYAR["adres_100m"]), kucuk_bolge=int((alan < KUCUK_KM2).sum()), sinir=dict(dosya=sinir.relative_to(KOK).as_posix(), sha256=ozet_kodu(sinir)), birim="Kişi, tahmin. Bölge sınırına göre toplandı, hücre alan payıyla",
             sutunlar=dict(fnid="FEWS NET bölge kodu", nufus="Kişi. Boşsa bilinmiyor, 0 ise ızgarada yaşayan yok", yil="Tahminin yılı", alan_km2="Bölgenin alanı", veri_payi="Bölge alanının ızgarada değeri olan payı", hucre="Bölgeye değen hücre sayısı"))
    TABLO.mkdir(parents=True, exist_ok=True)
    for hedef, icerik in ((yol, b), (kunye_yolu(yol), json.dumps(k, ensure_ascii=False, indent=1).encode())): g = hedef.with_name(hedef.name + ".yeni"); g.write_bytes(icerik); os.replace(g, hedef)
    return yol


def hazirla(u, yeniden=False):
    """Tablonun yolu. Tablo yoksa ya da sınır, ızgara ya da kural değiştiyse yeniden hesaplanır. Izgara silinmişse sağlam tablo kullanılır."""
    yol = TABLO / f"nufus_{u}.csv"; k = kunye_oku(yol); ham = kunye_oku(IZGARA)
    guncel = yol.exists() and k and ozet_kodu(yol) == k["sha256"] and (k["yil"], k["kural"]) == (YIL, KURAL) and k["sinir"]["sha256"] == ozet_kodu(SINIR / f"fews_aclik_{u}.geojson") and k["izgara"]["sha256"] == ham.get("sha256", k["izgara"]["sha256"])
    if guncel and not yeniden: return yol
    print(f"nüfus {u}: hesaplanıyor", flush=True); return hesapla(u)


def oku(u):
    """{bölge: (nüfus tam sayı ya da None, bölge güvenilir tahmin için çok mu küçük)}"""
    with open(hazirla(u), encoding="utf-8", newline="") as d: return {s["fnid"]: (tam(s["nufus"]), float(s["alan_km2"]) < KUCUK_KM2) for s in csv.DictReader(d)}


def tam(n):
    """Tam sayıya yuvarlar. Yarım kişiden az ama sıfır olmayan değer 1 olur: 0 yalnız ızgarada gerçekten kimse yoksa yazılır."""
    return None if n == "" else 0 if float(n) == 0 else max(1, int(float(n) + .5))


if __name__ == "__main__":
    for u in ULKELER:
        hazirla(u, "--yeniden" in sys.argv); t = oku(u); n = {a: b[0] for a, b in t.items()}; print(f"{u}: {len(n)} bölge, toplam {sum(v or 0 for v in n.values()):,} kişi ({YIL}), bilinmeyen {sum(v is None for v in n.values())}, sıfır {sum(v == 0 for v in n.values())}, {KUCUK_KM2} km²'den küçük {sum(b[1] for b in t.values())}", flush=True)
