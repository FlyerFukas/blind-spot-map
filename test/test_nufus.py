"""Bölge başına nüfus (kod/temizle/nufus.py). Küçük elle kurulmuş ızgarayla, internet gerekmez. Son test üretilmiş tablolara ve siteye bakar, yoksa atlanır."""
import csv, io, json, sys, tomllib
from contextlib import contextmanager
from pathlib import Path
import numpy as np, pytest, rasterio, shapely
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

KOK = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(KOK / "kod/temizle"))
import nufus as N

YOK = -200.0
# 3 x 3 km. Ortadaki hücrede 400 kişi var, hepsi batı yarısında. Sağ üst köşe deniz (veri yok), sol alt köşe gerçekten boş (0).
INCE = np.full((30, 30), 1.0); INCE[10:20, 10:20] = 0; INCE[10:20, 10:15] = 8; INCE[20:30, 0:10] = 0; INCE[0:10, 20:30] = YOK
KABA = np.where(INCE == YOK, 0, INCE).reshape(3, 10, 3, 10).sum(axis=(1, 3)); KABA[0, 2] = YOK


@contextmanager
def izgara(a, kenar):
    with MemoryFile() as m:
        with m.open(driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype="float64", crs="ESRI:54009", transform=from_origin(0, 3000, kenar, kenar), nodata=YOK) as r: r.write(a, 1)
        with m.open() as r: yield r


def topla(g, ince=True):
    with izgara(KABA, 1000) as k, izgara(INCE, 100) as i: return N.topla(k, i if ince else None, g)


@pytest.mark.parametrize("ad, g, beklenen", [
    ("tam hücre", shapely.box(1000, 1000, 2000, 2000), 400), ("insanların olduğu yarı", shapely.box(1000, 1000, 1500, 2000), 400), ("boş yarı, gerçek sıfır", shapely.box(1510, 1010, 1990, 1990), 0),
    ("100 m hücresinin yarısı", shapely.box(1000, 1900, 1050, 2000), 4), ("yalnız boş köşe", shapely.box(0, 0, 1000, 1000), 0), ("denizle yarı yarıya", shapely.box(1500, 2000, 2500, 3000), 50),
    ("yalnız deniz: bilinmiyor", shapely.box(2100, 2100, 2900, 2900), None), ("hepsi, deniz eksi 200 saymaz", shapely.box(0, 0, 3000, 3000), 400 + 600)])
def test_toplama(ad, g, beklenen): n = topla(g)[0]; assert n is None if beklenen is None else n == pytest.approx(beklenen), ad


def test_sinirdaki_kisi_iki_bolgede_sayilmaz():
    """Hücrelerin ortasından geçen eğri bir sınır. İki yanın toplamı bütüne eşit olmalı, 100 m ızgarayla da onsuz da."""
    sol = shapely.Polygon([(0, 0), (1130, 0), (1370, 1440), (1210, 3000), (0, 3000)]); sag = shapely.box(0, 0, 3000, 3000) - sol
    for ince in (True, False): assert topla(sol, ince)[0] + topla(sag, ince)[0] == pytest.approx(1000)


def test_sifir_ile_bilinmeyen_karismaz(): assert [N.tam(x) for x in ("", "0.0", "0.3", "12.5")] == [None, 0, 1, 13]


def test_ayar_iki_yerde_ayni():
    """Küçük bölge sınırı iki ayarda ve indirilen tablonun açıklamasında aynı olmalı."""
    oku = lambda y: tomllib.loads((KOK / y).read_text(encoding="utf-8")); km = oku("ayar/kaynaklar.toml")["kaynak"]["ghs_pop"]["kucuk_km2"]
    assert oku("ayar/veritabani.toml")["kural"]["nufus_kucuk_km2"] == km and f" {km} " in next(s["tr"] for s in oku("harita/metin.toml")["sutun"] if s["ad"] == "population_unreliable")


SITE = KOK / "yayin/izinli"; VAR = (SITE / "index.html").exists() and all((N.TABLO / f"nufus_{u}.csv").exists() for u in N.ULKELER)
@pytest.mark.skipif(not VAR, reason="nüfus tablosu ya da üretilmiş site yok")
def test_tablo_karne_csv_geojson_ve_ozet_ayni():
    j = lambda y: json.loads((SITE / y).read_text(encoding="utf-8")); tablo = {}; karne, ozet = j("veri/karneler.json"), j("veri/ozet.json")["nufus"]
    for u in N.ULKELER: tablo |= {s["fnid"]: (N.tam(s["nufus"]), float(s["alan_km2"]) < N.KUCUK_KM2, int(s["yil"])) for s in csv.DictReader(open(N.TABLO / f"nufus_{u}.csv", encoding="utf-8"))}
    c = {s["area_id"]: (int(s["population_estimate"]) if s["population_estimate"] else None, s["population_unreliable"] == "true", int(s["population_year"])) for s in csv.DictReader(io.StringIO((SITE / "indir/blind-spot-regions.csv").read_text(encoding="utf-8-sig")))}
    g = {f["id"]: tuple(f["properties"][a] for a in ("population_estimate", "population_unreliable", "population_year")) for f in j("indir/blind-spot-regions.geojson")["features"]}
    assert len(tablo) == 2589 and tablo == c == g == {no: (k.get("nufus"), k.get("nufus_guvensiz", False), ozet["yil"]) for no, k in karne.items()}
    for u, o in [(None, ozet["hepsi"]), *ozet["ulkeler"].items()]:
        kk = [k for k in karne.values() if u in (None, k["ulke"])]; assert o == dict(bolgeler=sum(k.get("nufus") or 0 for k in kk), kriz=sum(k.get("nufus") or 0 for k in kk if k["aclik"]["duzey"] >= 3), bilinmeyen_bolge=sum("nufus" not in k for k in kk))
    assert ozet["kucuk_bolge"] == sum(x[1] for x in tablo.values())


@pytest.mark.skipif(not VAR, reason="üretilmiş site yok")
def test_sayfada_aclik_ve_susuzluk_kisi_sayisi_gibi_yazilmaz():
    import re
    for y in ("index.html", "en/index.html"):
        s = (SITE / y).read_text(encoding="utf-8"); m = json.loads(re.search(r'id="metin">(.*?)</script>', s, re.S)[1])
        assert not re.search(r"su krizi|water crisis|kişi aç\b|krizdeki kişi|people in crisis|aç kişi yaşıyor", s, re.I), y
        for a in ("a_nufus", "n_kaynak"): assert "{nufus_yil}" in m["metin"][a] and ("tahmin" in m["metin"][a] or "estimate" in m["metin"][a]) and "GHS-POP" in m["metin"][a]
