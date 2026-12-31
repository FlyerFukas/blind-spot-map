"""Ham katman: veri/ altındaki dosyaları olduğu gibi (metin olarak) ham şemasına koyar. Hiçbir değeri yorumlamaz.
Dosyanın özet kodu künyesindekiyle tutmuyorsa yüklemez: ham dosya değişmiş ya da yarım kalmıştır."""
import csv, hashlib, io, json, tomllib
from pathlib import Path
import geopandas as gp, shapely

KOK = Path(__file__).resolve().parents[2]
oku = lambda ad: tomllib.loads((KOK / "ayar" / ad).read_text(encoding="utf-8"))
def birles(a, b): return a | {k: birles(a.get(k, {}), v) if isinstance(v, dict) else v for k, v in b.items()}
# İzni netleşmemiş kaynakların ayarı ayrı dosyada. Dosya yoksa (açık depo) bu kaynaklar ve depoda olmayan iklim tabloları boş kalabilir, varsa eksik dosya yine hatadır.
TAM = (KOK / "ayar/bekleyen.toml").exists()
EK = oku("bekleyen.toml") if TAM else {}
AYAR = birles(oku("veritabani.toml"), EK.get("veritabani", {})); AYAR["ham"] += EK.get("ham", [])
ULKELER, KAYNAKLAR = birles(oku("ulkeler.toml"), EK.get("ulke", {})), oku("kaynaklar.toml")["kaynak"]


csv.field_size_limit(10**9)   # WPdx'in geçmiş sütunu uzun olabiliyor


class BozukVeri(Exception):
    """Veri okundu ama güvenilmez. Kurulum durur, eski veritabanı yerinde kalır."""


def tirnak(s): return '"' + s.replace('"', '""') + '"'


def kunyeli(yol, satir=None):
    """Dosyanın baytları ve künyesi. Künyesiz ya da özet kodu tutmayan dosya kullanılmaz."""
    if not (y := yol.with_name(yol.name + ".kunye.json")).exists(): raise BozukVeri(f"künyesi yok: {yol.name}")
    b, k = yol.read_bytes(), json.loads(y.read_text(encoding="utf-8"))
    if hashlib.sha256(b).hexdigest() != k["sha256"]: raise BozukVeri(f"özet kodu künyesiyle tutmuyor, dosya değişmiş ya da yarım: {yol.name}")
    return b, k


def kaydet(c, tablo, u, izin, yol, k, satir):
    c.execute("INSERT INTO ham.dosya VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (tablo, u, izin, yol.relative_to(KOK).as_posix(), k["sha256"], k["indirme_zamani"], satir, json.dumps(k, ensure_ascii=False)))


def tablo_ac(c, ad, sutun, ek=""):
    c.execute(f"CREATE TABLE IF NOT EXISTS ham.{ad} (ulke text, izin text, satir int, {', '.join(tirnak(s) + ' text' for s in sutun)}{ek})")


def csv_yukle(c, t, u):
    yol = KOK / t["dosya"].format(KOD=u, kod=u.lower()); b = ULKELER[u]; ad = t["tablo"]
    tablo_ac(c, ad, t["sutun"])
    if t.get("ozel") and ad not in b.get("adres", {}) or ad in b.get("yok", {}): return 0
    if not yol.exists():
        if t.get("bulunmayabilir") or not TAM and "izin_bekleyen" in t["dosya"]: return 0
        raise BozukVeri(f"dosya yok: {yol.relative_to(KOK)}. Bu ülkede o kaynak yoksa ulkeler.toml'a yok.{ad} yazılır")
    bayt, k = kunyeli(yol); r = csv.reader(io.StringIO(bayt.decode("utf-8-sig", "replace"), newline="")); bas = next(r)
    if eksik := set(t["sutun"]) - set(bas): raise BozukVeri(f"{yol.name}: sütun eksik {sorted(eksik)}")
    sira = [bas.index(s) for s in t["sutun"]]; n = 0
    with c.copy(f"COPY ham.{ad} FROM STDIN") as f:
        for n, s in enumerate(r, 1): f.write_row((u, t["izin"], n, *(s[i].strip() or None for i in sira)))
    if n != k["satir"]: raise BozukVeri(f"{yol.name}: künye {k['satir']} satır diyor, {n} okundu")
    kaydet(c, ad, u, t["izin"], yol, k, n); return n


def iklim_yukle(c, t, u):
    """Dosyada her ay bir sütun. Tabloda satır olur. hava dosyasında da gösterge sütunları satıra döner."""
    n = 0; c.execute("CREATE TABLE IF NOT EXISTS ham.iklim (ulke text, izin text, k text, gosterge text, ay text, deger text)")
    if not TAM and not list((KOK / t["dosya"]).parent.glob(f"*_{u}.csv")): return 0
    for g in (*KAYNAKLAR["iklim"]["gostergeler"], "hava"):
        yol = KOK / t["dosya"].format(KOD=u, gosterge=g); bayt, k = kunyeli(yol); m = 0
        with c.copy("COPY ham.iklim FROM STDIN") as f:
            for s in csv.DictReader(io.StringIO(bayt.decode("utf-8-sig"))):
                kod = s.pop("k"); ay = s.pop("ay", None); m += 1
                for ad, d in s.items(): f.write_row((u, t["izin"], kod, ad if ay else g, ay or ad, d or None)); n += 1
        kaydet(c, "iklim", u, t["izin"], yol, k, m)
    return n


def cokgen(c, tablo, sutun, d, u, izin):
    """Çokgenleri yazar. Geometri de geldiği gibi, onarım temiz katmanda."""
    tablo_ac(c, tablo, sutun, ", geom geometry(Geometry, 4326)")
    w = shapely.to_wkb(shapely.set_srid(shapely.force_2d(d.geometry.values), 4326), hex=True, include_srid=True)
    with c.copy(f"COPY ham.{tablo} FROM STDIN") as f:
        for i, (g, *s) in enumerate(zip(w, *(d[a] for a in sutun)), 1): f.write_row((u, izin, i, *(None if x is None or x != x else str(x) for x in s), g))


def sekil_yukle(c, u):
    """Sınırlar: FEWS NET bölgeleri, OCHA ülke ve ilçeleri, IPC alanları, iklim tablosunun ilçeleri."""
    yol = KOK / f"veri/fews/ham/fews_aclik_{u}.geojson"; b, k = kunyeli(yol); d = gp.read_file(io.BytesIO(b)); d["reporting_date"] = d.reporting_date.astype(str).str[:10]
    if len(d) != k["satir"]: raise BozukVeri(f"{yol.name}: künye {k['satir']} diyor, {len(d)} okundu")
    cokgen(c, "fews_bolge", ["fnid", "geographic_unit_full_name", "geographic_unit_name", "unit_type", "scenario", "value", "reporting_date"], d[d.geometry.notna()], u, "açık"); kaydet(c, "fews_bolge", u, "açık", yol, k, len(d))
    yol = KOK / f"veri/acik/ham/ocha/{u.lower()}_admin_boundaries.geojson.zip"; _, k = kunyeli(yol)
    for n in (0, 2):
        d = gp.read_file(f"zip://{yol}!{u.lower()}_admin{n}.geojson")
        for a in ("adm1_name", "adm2_name", "adm2_pcode"): d[a] = d[a] if a in d else None
        d["duzey"] = n; cokgen(c, "ocha", ["duzey", "adm2_pcode", "adm2_name", "adm1_name"], d, u, "açık")
    kaydet(c, "ocha", u, "açık", yol, k, k["satir"])
    yol = KOK / f"veri/ipc/ham/ipc_{u.lower()}.geojson"; b, k = kunyeli(yol); d = gp.read_file(io.BytesIO(b))
    cokgen(c, "ipc_alan", ["title", "ipc_period", "overall_phase"], d, u, "bekliyor"); kaydet(c, "ipc_alan", u, "bekliyor", yol, k, len(d))
    # İklim ilçelerinin sınırı bizde yok (izni ülkeye göre değişiyor). Yalnız alan payını hesaplamak için okunur, hazır katmana geçmez.
    yol = KOK / KAYNAKLAR["iklim"]["orman"] / AYAR["iklim_sinir"]
    if not TAM and not yol.exists(): c.execute("CREATE TABLE IF NOT EXISTS ham.iklim_sinir (ulke text, izin text, satir int, \"shapeID\" text, geom geometry(Geometry, 4326))"); return
    d = gp.read_file(yol, where=f"shapeGroup='{u}'"); cokgen(c, "iklim_sinir", ["shapeID"], d, u, "açık")


def yukle(c, ulkeler, bildir=print):
    c.execute("CREATE TABLE ham.dosya (tablo text, ulke text, izin text, yol text, sha256 text, indirme_zamani timestamptz, satir int, kunye jsonb)")
    for u in ulkeler:
        sayi = {}
        for t in AYAR["ham"]: sayi[t["tablo"]] = sayi.get(t["tablo"], 0) + (iklim_yukle if t["tablo"] == "iklim" else csv_yukle)(c, t, u)
        sekil_yukle(c, u); bildir(f"  ham {u}: " + ", ".join(f"{a} {n}" for a, n in sayi.items() if n))
