"""İndiricilerin testleri. Ağa çıkmaz: requests.get yerine sahte cevap konur, dosyalar geçici klasöre yazılır.
Çalıştır: python -X utf8 -m pytest test -q"""
import hashlib, io, json, sys, tempfile, threading, zipfile
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kod/indir"))
import indir, kaynaklar, ortak

KENYA_WFP = "date,market,latitude,longitude,commodity,unit,pricetype,currency,price\n"
SATIR = "2026-11-15,Lodwar,3.1,35.6,Maize,KG,Retail,KES,80\n"
YOL = "veri/acik/ham/wfp/wfp_food_prices_ken.csv"


@pytest.fixture(autouse=True)
def sahte(monkeypatch):
    """Sahte ağ: cevap(adres) -> bayt, (kod, bayt) ya da hata. Gidilen adresler s.istek'te birikir."""
    gecici = tempfile.TemporaryDirectory(); s = SimpleNamespace(istek=[], cevap=None, kok=Path(gecici.name))

    def get(adres, **_):
        s.istek.append(adres); c = s.cevap(adres)
        if isinstance(c, Exception): raise c
        r = requests.Response(); r.status_code, r._content = c if isinstance(c, tuple) else (200, c); r.url = adres; return r
    monkeypatch.setattr(ortak.requests, "get", get); monkeypatch.setattr(ortak.time, "sleep", lambda _: None)
    monkeypatch.setattr(ortak, "KOK", s.kok); monkeypatch.setattr(ortak, "_kapilar", {}); yield s; gecici.cleanup()


def wfp_cevabi(govde):
    paket = json.dumps({"result": {"resources": [{"name": "Kenya - Food Prices", "format": "CSV", "url": "https://data.humdata.org/x/wfp_food_prices_ken.csv", "last_modified": "2026-12-27T08:00:00"}]}}).encode()
    return lambda adres: paket if "package_show" in adres else govde() if callable(govde) else govde


def test_saglam_dosya_kunyesiyle_yazilir(sahte):
    govde = (KENYA_WFP + SATIR * 4).encode(); sahte.cevap = wfp_cevabi(govde); kaynaklar.wfp("KEN")
    k = json.loads((sahte.kok / (YOL + ".kunye.json")).read_text(encoding="utf-8"))
    assert (sahte.kok / YOL).read_bytes() == govde and k["sha256"] == hashlib.sha256(govde).hexdigest()
    assert k["satir"] == 4 and k["en_yeni_veri"]["tarih"] == "2026-11-15" and k["en_yeni_veri"]["sutun"] == "date"
    assert all(k[a] for a in ("adres", "izin", "indirme_zamani", "yenilenme", "birim", "bilinen_kusur", "sutunlar"))


@pytest.mark.parametrize("govde, neden", [
    (b"", "boş cevap"),
    (KENYA_WFP.encode(), "satır yok"),
    (b"<html><body>Bakimdayiz</body></html>\n<p>x</p>", "beklenen sütun yok"),
    ((KENYA_WFP.replace("price\n", "fiyat\n") + SATIR * 4).encode(), "beklenen sütun yok"),
    ((KENYA_WFP + SATIR.replace(",80", ",") * 4).encode(), "tamamen boş"),
    ((KENYA_WFP + SATIR.replace("2026-11-15", "bilinmiyor") * 4).encode(), "geçerli tarih yok"),
    ((KENYA_WFP + SATIR).encode(), "önceki dosyada 4 satır"),
    ((503, b"mesgul"), "4 denemede alınamadı"),
    (requests.ConnectionError("koptu"), "koptu"),
])
def test_bozuk_indirme_hata_verir_eski_dosya_kalir(sahte, govde, neden):
    sahte.cevap = wfp_cevabi((KENYA_WFP + SATIR * 4).encode()); kaynaklar.wfp("KEN")
    once = {y: y.read_bytes() for y in sahte.kok.rglob("*") if y.is_file()}
    sahte.cevap = wfp_cevabi(govde)
    with pytest.raises(ortak.BozukVeri, match=neden): kaynaklar.wfp("KEN")
    assert {y: y.read_bytes() for y in sahte.kok.rglob("*") if y.is_file()} == once


def test_once_bos_sonra_dolu_gelirse_yeniden_dener(sahte):
    govdeler = iter([b"", (503, b"x"), (KENYA_WFP + SATIR).encode()]); sahte.cevap = wfp_cevabi(lambda: next(govdeler)); kaynaklar.wfp("KEN")
    assert (sahte.kok / YOL).exists()


def test_bulunamadi_icin_yeniden_denenmez(sahte):
    sahte.cevap = lambda a: (404, b"yok")
    with pytest.raises(ortak.BozukVeri, match="404"): ortak.al("https://ornek.org/a")
    assert len(sahte.istek) == 1


def test_gelecek_tarih_en_yeni_sayilmaz():
    t = pd.DataFrame({"a": ["2023-07-30", "2092-05-08", "?"]}); o = ortak.ozetle(t, ["a"], ortak.tarih_oku(t.a), "a")["en_yeni_veri"]
    assert (o["tarih"], o["gelecek_tarihli_satir"], o["tarihi_okunamayan_satir"]) == ("2023-07-30", 1, 1)


def wpdx_cevabi(sayi):
    sutun = ortak.KAYNAK["wpdx"]["beklenen"] + ["clean_adm1", "clean_adm4"]
    def cevap(a):
        if "/api/views/" in a: return json.dumps({"rowsUpdatedAt": 1798614821, "columns": [{"fieldName": s} for s in sutun]}).encode()
        if ".json" in a: return json.dumps([{"n": str(sayi)}]).encode()
        return b"row_id,source,lat_deg,lon_deg,report_date,status_id,clean_country_id\n1,X,3.1,35.6,2023-05-04T00:00:00.000,Yes,KEN\n"
    return cevap


def test_wpdx_gadm_sutunlarini_istemez_ve_eksik_satiri_yakalar(sahte):
    sahte.cevap = wpdx_cevabi(1); kaynaklar.wpdx("KEN"); assert not any("clean_adm" in a for a in sahte.istek)
    sahte.cevap = wpdx_cevabi(2)
    with pytest.raises(ortak.BozukVeri, match="2 satır sayıyor, 1 geldi"): kaynaklar.wpdx("KEN")


def test_fews_fiyatinda_ucuncu_taraf_ayri_klasore_gider(sahte):
    bas = "market,market_id,product,source_organization,period_date,price_type,unit,currency,value\n"
    satir = "".join(f'A,1,Su,"{k}",2026-11-30,Retail,kg,KES,{d}\n' for k, d in (("FEWS NET", "3.0000"), ("KNBS, Kenya", "4"), ("Kurum/FEWS NET, Somalia", "5"), ("FEWS NET, Somalia", "6")))
    sahte.cevap = lambda a: b"id,name,urban_rural,latitude,longitude\n1,A,Urban,1,2\n" if "/market." in a else (bas + satir).encode()
    kaynaklar.fews_fiyat("KEN"); oku = lambda y: list(pd.read_csv(sahte.kok / y).source_organization)
    assert oku("veri/fews/ham/fews_fiyat_KEN.csv") == ["FEWS NET", "FEWS NET, Somalia"]
    assert oku("veri/izin_bekleyen/ham/fews_fiyat/fews_fiyat_KEN.csv") == ["KNBS, Kenya", "Kurum/FEWS NET, Somalia"]


def test_ocha_zipindeki_idari_duzeyleri_sayar(sahte):
    oge = lambda d: json.dumps({"features": [{"properties": {f"adm{i}_{a}": "x" for i in range(d + 1) for a in ("pcode", "name")} | {"valid_from": "2019-10-31"}, "geometry": {"type": "Polygon"}}] * (d + 1)})
    def zip_yap(*adlar):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z: [z.writestr(a, oge(d)) for a, d in adlar]
        return b.getvalue()
    paket = json.dumps({"result": {"resources": [{"name": "ken_admin_boundaries.geojson.zip", "format": "GeoJSON", "url": "https://data.humdata.org/x/ken_admin_boundaries.geojson.zip"}]}}).encode()
    icerik = zip_yap(("ken_admin0.geojson", 0), ("ken_admin1.geojson", 1), ("ken_admin2.geojson", 2), ("ken_adminlines.geojson", 0), ("ken_admincapitals.geojson", 0))
    sahte.cevap = lambda a: paket if "package_show" in a else icerik; kaynaklar.ocha("KEN")
    k = json.loads(next(sahte.kok.rglob("*.kunye.json")).read_text(encoding="utf-8"))
    assert k["duzeyler"] == {"ken_admin0.geojson": 1, "ken_admin1.geojson": 2, "ken_admin2.geojson": 3} and k["satir"] == 6
    icerik = b"PK bozuk"
    with pytest.raises(ortak.BozukVeri, match="zip açılmadı"): kaynaklar.ocha("KEN")
    icerik = zip_yap(("ken_adminlines.geojson", 0))
    with pytest.raises(ortak.BozukVeri, match="idari düzey dosyası yok"): kaynaklar.ocha("KEN")


def test_grid3_sayfalari_toplar_kisi_adini_istemez(sahte):
    def cevap(a):
        if "returnCountOnly" in a: return b'{"count": 3}'
        i = int(a.split("resultOffset=")[1].split("&")[0])
        return json.dumps({"features": [{"attributes": dict(FID=j, timestamp=1589328000000, statename="A", lganame="B", water_typ="Well"), "geometry": {"x": 7.1, "y": 6.1}} for j in range(i, min(i + 2, son))]}).encode()
    son = 3; sahte.cevap = cevap; assert kaynaklar.grid3("NGA")[0]["satir"] == 3 and not any("edit" in a or "edtor" in a for a in sahte.istek)
    son = 2
    with pytest.raises(ortak.BozukVeri, match="3 satır sayıyor, 2 geldi"): kaynaklar.grid3("NGA")


def test_nufus_izgarasi_yerine_gelen_web_sayfasi_kaydedilmez(sahte):
    """JRC'nin sitesi kapalıyken bağlantı hata yerine bir web sayfası döndürüyor."""
    sahte.cevap = lambda a: b"<!doctype html><html>" + b"x" * 102730
    with pytest.raises(ortak.BozukVeri, match="TIFF değil, 102751 bayt"): kaynaklar.ghs_pop("hep")
    assert not [y for y in sahte.kok.rglob("*") if y.is_file()]


def test_yasak_sunucuya_istek_gitmez(sahte):
    yasak = ortak.GENEL["yasak_sunucular"]; assert yasak
    for a in [f"https://{on}{y}/v3/x" for y in yasak for on in ("api.", "")]:
        with pytest.raises(PermissionError): ortak.al(a)
    assert sahte.istek == []


def test_ayni_sunucuya_sinirdan_cok_istek_gitmez(sahte):
    durum = dict(simdi=0, en_cok=0); kilit = threading.Lock(); bekle = threading.Event()
    def cevap(_):
        with kilit: durum["simdi"] += 1; durum["en_cok"] = max(durum["en_cok"], durum["simdi"])
        bekle.wait(.02)
        with kilit: durum["simdi"] -= 1
        return b"x"
    sahte.cevap = cevap; i = [threading.Thread(target=ortak.al, args=("https://fdw.fews.net/a",)) for _ in range(8)]
    [t.start() for t in i]; [t.join() for t in i]
    assert durum["en_cok"] == ortak.SUNUCU["fdw.fews.net"]["es_zamanli"]


def test_bir_kaynak_kalinca_otekiler_surer(sahte, monkeypatch, capsys):
    iyi = lambda u: [dict(yol="a", satir=1, en_yeni="", degisti=True)]; iyi.__name__ = "wfp"
    def ipc(u): raise ortak.BozukVeri("sahte")
    monkeypatch.setattr(kaynaklar, "TUM", [iyi, ipc]); monkeypatch.setattr(sys, "argv", ["indir.py"])
    n = len(ortak.ULKELER); assert indir.main() is True; assert f"{n} dosya sağlam, {n} indirme başarısız" in capsys.readouterr().out


def test_kodda_ulke_adi_yok():
    kod = "".join(y.read_text(encoding="utf-8") for y in Path(ortak.__file__).parent.glob("*.py")).lower()
    adlar = {str(d).lower() for u, b in ortak.ULKELER.items() for d in (f'"{u}"', f"'{u}'", b["ad"], b["hdx"])}
    assert [a for a in adlar if a in kod] == []
