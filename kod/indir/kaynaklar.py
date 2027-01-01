"""Her kaynak için bir indirici. Her biri bir ülkenin dosyalarını indirir, kaydet'in özetlerini liste olarak döndürür.
Ad ayardaki kaynak adıyla aynıdır (ayar/kaynaklar.toml), adres ve beklenen sütunlar oradan gelir."""
import io, re, zipfile
from pathlib import Path

import pandas as pd

import ortak
from ortak import KAYNAK, ULKELER, BozukVeri, al, csv_metin, csv_oku, dosya_al, json_al, kaydet, sekil_oku, tarih_oku


def paketten(adres, paket, *uyan):
    """HDX kataloğundaki paketin adı uyan dosyalarını, sırayla (adres, güncelleme günü) verir."""
    dosyalar = json_al(adres, id=paket)["result"]["resources"]; bulunan = []
    for u in uyan:
        d = [d for d in dosyalar if u.lower() in (d["name"].lower(), d["url"].rsplit("/", 1)[-1].lower(), d["format"].lower())]
        if not d: raise BozukVeri(f"{paket} paketinde {u} yok, var olanlar: {[d['name'] for d in dosyalar]}")
        bulunan.append((d[0]["url"], (d[0].get("last_modified") or d[0].get("created") or "")[:10]))
    return bulunan


def wpdx(ulke):
    """Su noktaları. GADM'dan gelen sütunlar hiç istenmez. Gelen satır, kaynağın kendi saydığı satırla karşılaştırılır."""
    k = KAYNAK["wpdx"]; kosul = f"clean_country_id='{ulke}'"; bilgi = json_al(k["sutun_listesi"])
    sutun = [s["fieldName"] for s in bilgi["columns"] if not s["fieldName"].startswith((":", *k["atilan_on_ek"]))]
    atilan = [s["fieldName"] for s in bilgi["columns"] if s["fieldName"] not in sutun]
    beklenen = int(json_al(k["adres"].replace(".csv", ".json"), **{"$select": "count(*) as n", "$where": kosul})[0]["n"])
    b, t, adres = dosya_al(k["adres"], {"$select": ",".join(sutun), "$where": kosul, "$order": "row_id", "$limit": 5_000_000})
    if len(t) != beklenen: raise BozukVeri(f"kaynak {beklenen} satır sayıyor, {len(t)} geldi")
    return [kaydet("wpdx", ulke, f"wpdx_{ulke}.csv", b, t, adres, atilan_sutunlar=atilan, kaynakta_guncelleme=f"{pd.Timestamp(bilgi['rowsUpdatedAt'], unit='s'):%Y-%m-%d}")]


def fews_aclik(ulke):
    """Açlık. Tablo: gözlem ve tahminlerin hepsi. Şekil: en yeni gözlemin bölge sınırları."""
    k = KAYNAK["fews_aclik"]; iso = ULKELER[ulke]["iso2"]
    b, t, adres = dosya_al(k["adres"] + ".csv", dict(country_code=iso, start_date=k["baslangic"]))
    gozlem = t[(t.scenario == "CS") & t.unit_type.str.startswith("fsc")]
    tablo = kaydet("fews_aclik", ulke, f"fews_aclik_{ulke}.csv", b, t, adres, tarih=tarih_oku(gozlem.reporting_date))
    son = gozlem.reporting_date.max()
    b, s, adres = dosya_al(k["adres"] + ".geojson", dict(country_code=iso, scenario="CS", preference="best", start_date=son), sekil_oku)
    if yok := set(gozlem[gozlem.reporting_date == son].fnid) - set(s[s.geometry.notna()].fnid): raise BozukVeri(f"{len(yok)} bölgenin sınırı gelmedi")
    return [tablo, kaydet("fews_aclik", ulke, f"fews_aclik_{ulke}.geojson", b, s, adres, beklenen=k["beklenen"] + ["geometry"])]


def fews_fiyat(ulke):
    """Pazar fiyatları ve pazar listesi. Derleyeni FEWS NET olmayan satırlar izin bekleyen klasöre ayrılır."""
    k = KAYNAK["fews_fiyat"]; iso = ULKELER[ulke]["iso2"]
    t, adres = al(k["adres"], dict(country_code=iso, start_date=k["baslangic"]), csv_metin); sonuc = []
    if eksik := set(k["beklenen"]) - set(t): raise BozukVeri(f"beklenen sütun yok: {sorted(eksik)}")
    kendi = t.source_organization.str.match(r"FEWS NET(,|$)")
    for parca, ek in ((t[kendi], dict(suzgec="source_organization FEWS NET olan satırlar")),
                      (t[~kendi], dict(suzgec="source_organization FEWS NET olmayan satırlar", klasor=k["klasor_ucuncu_taraf"], izin=k["izin_ucuncu_taraf"]))):
        if parca.empty: continue
        b = parca.to_csv(index=False, lineterminator="\n").encode(); p = csv_oku(b)
        sonuc.append(kaydet("fews_fiyat", ulke, f"fews_fiyat_{ulke}.csv", b, p, adres, tarih=tarih_oku(p[p.value.notna()].period_date), derleyenler=p.source_organization.value_counts().to_dict(), **ek))
    b, p, adres = dosya_al(k["pazar_adresi"], dict(country_code=iso))
    return sonuc + [kaydet("fews_fiyat", ulke, f"fews_pazar_{ulke}.csv", b, p, adres, tarih=False, beklenen=k["beklenen_pazar"], kaynak="FEWS NET pazar listesi",
                           birim="Satır başına bir pazar. Koordinat derece (WGS84)", bilinen_kusur=k["kusur_pazar"] + k["kusur"][1:], izin=k["izin"] | dict(ham_satirlar="Evet"))]


def wfp(ulke):
    """Gıda fiyatları."""
    ad = f"wfp_food_prices_{ulke.lower()}.csv"; [(url, gun)] = paketten(KAYNAK["wfp"]["paket"], f"wfp-food-prices-for-{ULKELER[ulke]['hdx']}", ad)
    b, t, adres = dosya_al(url); return [kaydet("wfp", ulke, ad, b, t, adres, kaynakta_guncelleme=gun)]


def ipc(ulke):
    """Açlık analizleri: bütün geçmişiyle alan tablosu ve son analizin alan sınırları."""
    k = KAYNAK["ipc"]; adlar = [f"ipc_{ulke.lower()}_area_long.csv", f"ipc_{ulke.lower()}.geojson"]
    (url, gun), (url_s, gun_s) = paketten(k["paket"], f"{ULKELER[ulke]['hdx']}-acute-food-insecurity-country-data", *adlar)
    b, t, adres = dosya_al(url); tablo = kaydet("ipc", ulke, adlar[0], b, t, adres, kaynakta_guncelleme=gun)
    b, s, adres = dosya_al(url_s, oku=sekil_oku)
    return [tablo, kaydet("ipc", ulke, adlar[1], b, s, adres, tarih=tarih_oku(t[k["tarih_sutunu"]], k["tarih_bicimi"]), tarih_sutunu=f"{adlar[0]}: {k['tarih_sutunu']}",
                          beklenen=k["beklenen_sekil"], kaynakta_guncelleme=gun_s, bilinen_kusur=k["kusur"] + k["kusur_sekil"] + k["kusur_ulke"].get(ulke, []))]


def ocha(ulke):
    """İl ve ilçe sınırları. Zip geldiği gibi durur, içindeki idari düzeyler sayılır."""
    ad = f"{ulke.lower()}_admin_boundaries.geojson.zip"; [(url, gun)] = paketten(KAYNAK["ocha"]["paket"], f"cod-ab-{ulke.lower()}", ad)

    def oku(b):
        try: z = zipfile.ZipFile(io.BytesIO(b))
        except zipfile.BadZipFile: raise ValueError("zip açılmadı")
        return {a: sekil_oku(z.read(a)) for a in sorted(z.namelist()) if re.search(r"_admin\d\.geojson$", a)}
    b, duzey, adres = dosya_al(url, oku=oku)
    if not duzey: raise BozukVeri("zip içinde idari düzey dosyası yok")
    return [kaydet("ocha", ulke, ad, b, pd.concat(duzey.values(), ignore_index=True), adres, kaynakta_guncelleme=gun, duzeyler={a: len(t) for a, t in duzey.items()})]


def grid3(ulke):
    """Su noktaları. Servis sayfa sayfa verir, toplam servisin kendi saydığıyla karşılaştırılır."""
    k = KAYNAK["grid3"]; adres = ULKELER[ulke]["adres"]["grid3"]; sutun = ",".join(k["alinan"]); toplam = json_al(adres, where="1=1", returnCountOnly="true", f="json")["count"]; satir = []
    while len(satir) < toplam:
        s = json_al(adres, where="1=1", outFields=sutun, outSR=4326, orderByFields="FID", resultOffset=len(satir), f="json").get("features")
        if not s: raise BozukVeri(f"servis {toplam} satır sayıyor, {len(satir)} geldi")
        satir += [n["attributes"] | n["geometry"] for n in s]
    b = pd.DataFrame(satir).to_csv(index=False, lineterminator="\n").encode()
    return [kaydet("grid3", ulke, f"grid3_{ulke}.csv", b, csv_oku(b), f"{adres}?where=1=1&outFields={sutun}&outSR=4326&f=json", atilan_sutunlar=k["atilan"])]


def iklim(ulke):
    """Kağıttaki Orman'ın ilçe tablolarından bu ülkenin satırlarını kopyalar. O klasöre yazmaz."""
    k = KAYNAK["iklim"]; orman = (ortak.KOK / k["orman"]).resolve(); tablolar = orman / k["tablolar"]; sonuc = []
    if not orman.exists(): raise BozukVeri("iklim indirilmez, bu depoda olmayan ayrı bir projenin klasöründen kopyalanır (ayar/kaynaklar.toml, orman)")
    ilce = pd.read_csv(orman / k["ulke_tablosu"], usecols=["k", "iso"], dtype=str); ilce = set(ilce[ilce.iso == ulke].k)

    def yaz(ad, t, yol, ay, **ek):
        t = t[t.k.isin(ilce)]
        if fark := ilce - set(t.k): raise BozukVeri(f"{len(fark)} ilçe {yol} içinde yok")
        b = t.to_csv(index=False, lineterminator="\n").encode()
        sonuc.append(kaydet("iklim", ulke, f"{ad}_{ulke}.csv", b, csv_oku(b, dtype={"k": str}), f"KagittakiOrman/{k['tablolar']}/{yol}", tarih=pd.Series(pd.to_datetime(ay, format="%Y-%m") + pd.offsets.MonthEnd()), **ek))
    metin = lambda y: csv_metin(Path(y).read_bytes())
    for g in k["gostergeler"]:
        t = metin(tablolar / f"{g}_adm2.csv"); yaz(g, t, f"{g}_adm2.csv", list(t.columns[1:]), tarih_sutunu="sütun adları (YYYY-AA), ayın son günü", beklenen=["k", max(t.columns[1:])])
    ay = {y.parent.name: metin(y) for y in sorted((tablolar / "hava").glob("*/adm2.csv"))}
    if not ay: raise BozukVeri("hava klasöründe ay yok")
    t = pd.concat([d.assign(ay=a) for a, d in ay.items()], ignore_index=True)
    yaz("hava", t, "hava/<ay>/adm2.csv", list(ay), tarih_sutunu="ay (klasör adı), ayın son günü", beklenen=k["beklenen_hava"], birim=k["birim_hava"])
    return sonuc


def izgara_oku(b):
    """Izgaranın künyelik özeti. Web sayfası ya da yarım dosya gelirse hata verir. Bütün hücreler okunur, sıkıştırması bozuk olan burada yakalanır."""
    if b[:4] not in (b"II*\0", b"II+\0", b"MM\0*", b"MM\0+"): raise ValueError(f"TIFF değil, {len(b)} bayt geldi, başı {b[:15]!r}. JRC sitesi kapalıyken dosya yerine web sayfası dönüyor")
    import rasterio; from rasterio.io import MemoryFile
    try:
        with MemoryFile(b) as m, m.open() as r:
            t = 0.0
            for _, p in r.block_windows(1): a = r.read(1, window=p); t += float(a[(a != r.nodata) & (a == a)].sum())
            return pd.DataFrame([dict(koordinat=r.crs.to_dict().get("proj") or r.crs.to_string(), hucre_m=abs(r.transform.a), genislik=r.width, yukseklik=r.height, veri_yok=r.nodata, toplam_kisi=round(t))])
    except rasterio.errors.RasterioError as e: raise ValueError(f"ızgara okunamadı: {e}") from e


def ghs_pop(_):
    """Nüfus ızgarası, bütün dünya tek dosya (yaklaşık 285 MB)."""
    k = KAYNAK["ghs_pop"]; b, t, adres = dosya_al(k["adres"], oku=izgara_oku)
    if (t.koordinat[0], t.hucre_m[0]) != ("moll", k["hucre_m"]) or not 7e9 < t.toplam_kisi[0] < 1e10: raise BozukVeri(f"beklenen ızgara değil: {t.iloc[0].to_dict()}")
    return [kaydet("ghs_pop", "dünya", k["adres"].rsplit("/", 1)[-1], b, t, adres, tarih=False, yil=k["yil"])]


TUM = [wpdx, fews_aclik, fews_fiyat, wfp, ipc, ocha, grid3, iklim, ghs_pop]
if ortak.TAM:   # yayın izni olmayan kaynakların indiricisi, açık depoda yoktur
    import bekleyen_indir; TUM[6:6] = bekleyen_indir.TUM
