"""İndirilen tablolar. Ana tabloya yalnız herkese açık kaynaklar girer, izni netleşmemiş kaynaklar ayrı dosyada durur."""
import csv, io, json, re
import shapely
import kaynaklar as K, sinir
from kuraklik import oku as _kurak   # yol karne.py'de eklenir

KURAK_AY = next(ay for _, ay in _kurak("ETH").values() if ay)   # son 12 ayın bittiği ay

HAL = dict(taze="fresh", eski="old", cok_eski="very_old", yok="no_record", tarihsiz="undated")
KAYNAK = "Hunger: FEWS NET. Water points: WPdx, CC BY-SA 4.0. Population: GHS-POP R2023A, European Commission JRC, CC BY 4.0, summed by area. Drought: SPEI-12, contains modified Copernicus information"   # her satırda durur, tablo tek başına kopyalansa da kaynağı kaybolmaz

def ana(k, ulke):
    w = k.su["wpdx"]; a = k.aclik
    return dict(area_id=k.no, country_code=k.ulke, country=ulke[k.ulke], area_name=k.ad, admin_areas=k.ust, livelihood_zone=k.kusak, hunger_phase=a.duzey, hunger_from=a.baslangic.isoformat(), hunger_to=a.bitis.isoformat(), phase_includes_aid=a.yardim_dahil,
                wpdx_records=w.kayit, wpdx_latest_record=w.en_yeni and w.en_yeni.isoformat(), wpdx_organisations=w.kurum, wpdx_status_3y=HAL[w.hal], population_estimate=k.nufus, population_year=K.NUFUS_YIL, population_unreliable=bool(k.nufus_guvensiz), drought_spei12=k.kurak, drought_month=KURAK_AY if k.kurak is not None else None, data_date=K.OLCU_GUNU, source=KAYNAK)

def csv_yaz(satirlar):
    """UTF-8 BOM ile: Excel harfleri doğru açar."""
    y = io.StringIO(newline=""); w = csv.DictWriter(y, satirlar[0]); w.writeheader()
    w.writerows({a: str(v).lower() if isinstance(v, bool) else v for a, v in s.items()} for s in satirlar)
    return y.getvalue().encode("utf-8-sig")

def gecerli(g):
    """Yuvarlamada kendine değen çokgeni onarır, yalnız alanları bırakır."""
    s = shapely.geometry.shape(g)
    if s.is_valid: return g
    p = [x for x in shapely.get_parts(shapely.make_valid(s)) if x.geom_type in ("Polygon", "MultiPolygon")]
    return sinir.geo(shapely.union_all(p), 6)

def benioku(m, surum):
    c = []; duz = lambda x: re.sub(r'<a href="([^"]+)">(.*?)</a>', r"\2 (\1)", x)   # düz metinde bağlantı açık yazılır
    for dil, bas, sutun in (("en", "BLIND SPOT MAP: DOWNLOADED FILES", "COLUMNS"), ("tr", "KÖR NOKTA HARİTASI: İNDİRİLEN DOSYALAR", "SÜTUNLAR")):
        t = m[dil]["metin"]; c += [bas, "", t["indir_not"], duz(t["indir_izin"]), t["k_onay"], t["uyari"], ""]
        for d, ad in (("ana", f"{K.CSV}, {K.GEOJSON}"), ("bekleyen", K.CSV_BEKLEYEN)):
            s = [x for x in m[dil]["sutun"] if x["dosya"] == d]
            if s: c += [f"{sutun}: {ad}", *([t["indir_bekleyen_not"]] if d == "bekleyen" else []), *(f"  {x['ad']}: {x['ne']}" for x in s), ""]
        c += [""]
    return "\r\n".join(c).strip().encode("utf-8-sig")

def dosyalar(karneler, geometri, m, surum):
    """karneler ve geometri aynı sırada. Sütun açıklaması eksik olan tablo üretilmez."""
    ulke = m["en"]["ulke"]; a = [ana(k, ulke) for k in karneler]; tablo = {"ana": a}
    c = {f"indir/{K.CSV}": csv_yaz(a)}
    c[f"indir/{K.GEOJSON}"] = json.dumps(dict(type="FeatureCollection", name="blind-spot-regions", data_date=K.OLCU_GUNU, source=KAYNAK, features=[dict(type="Feature", id=s["area_id"], properties={x: v for x, v in s.items() if x not in ("source", "data_date")}, geometry=gecerli(g)) for s, g in zip(a, geometri)]), ensure_ascii=False, separators=(",", ":")).encode()
    if surum == "tam": import bekleyen; tablo["bekleyen"] = [bekleyen.satir(k) for k in karneler]; c[f"indir/{K.CSV_BEKLEYEN}"] = csv_yaz(tablo["bekleyen"])
    for d, s in tablo.items(): assert list(s[0]) == [x["ad"] for x in m["tr"]["sutun"] if x["dosya"] == d], f"{d}: sütun açıklamaları tabloyla tutmuyor"
    c[f"indir/{K.BENIOKU}"] = benioku(m, surum); return c
