"""İndiricilerin ortak işi: iste (al), sağlam mı bak (ozetle), eskisinin yerine koy ve künyesini yaz (kaydet)."""
import hashlib, io, json, os, threading, time, tomllib
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import requests

KOK = Path(__file__).resolve().parents[2]
TAM = (KOK / "ayar/bekleyen.toml").exists()   # yayın izni olmayan kaynakların ayarı, açık depoda yoktur
_oku = lambda ad: tomllib.loads((KOK / "ayar" / ad).read_text(encoding="utf-8"))
def _birles(a, b): return a | {k: _birles(a.get(k, {}), v) if isinstance(v, dict) else v for k, v in b.items()}
_ek = _oku("bekleyen.toml") if TAM else {}
ULKELER = _birles(_oku("ulkeler.toml"), _ek.get("ulke", {}))
AYAR = _birles(_oku("kaynaklar.toml"), {a: _ek.get(a, {}) for a in ("sunucu", "kaynak")})
GENEL, SUNUCU, KAYNAK = AYAR["genel"], AYAR["sunucu"], AYAR["kaynak"]
azalma_kabul = False   # indir.py --azalsa-da ile açılır


class BozukVeri(Exception):
    """Cevap geldi ama işe yaramaz: boş, satırsız, sütunu eksik ya da yarım."""


# ---- istek ----
_kapilar, _kilit = {}, threading.Lock()


def _kapi(sunucu):
    with _kilit:
        return _kapilar.setdefault(sunucu, threading.Semaphore(SUNUCU.get(sunucu, SUNUCU["varsayilan"])["es_zamanli"]))


def al(adres, parametre=None, oku=None):
    """Adresi ister, (içerik ya da oku(içerik), tam adres) döndürür. Bağlantı hatası, meşgul sunucu ve boş ya da okunamayan
    cevap hatadır, bekleyip yeniden dener. Bulunamadı gibi kalıcı hatalarda denemez."""
    tam = requests.Request("GET", adres, params=parametre).prepare().url
    sunucu = urlsplit(tam).hostname
    if any(sunucu == y or sunucu.endswith("." + y) for y in GENEL["yasak_sunucular"]):
        raise PermissionError(f"{sunucu} ayarda yasak, istek atılmadı")
    for deneme in range(GENEL["deneme"]):
        if deneme:
            time.sleep(GENEL["bekle_sn"] * 2 ** (deneme - 1))
        with _kapi(sunucu):
            try:
                c = requests.get(tam, timeout=GENEL["zaman_asimi_sn"])
                if 400 <= c.status_code < 500 and c.status_code not in (408, 429):
                    raise BozukVeri(f"sunucu {c.status_code} dedi: {tam}")
                c.raise_for_status()
                if not c.content.strip():
                    raise ValueError("boş cevap")
                return (oku(c.content) if oku else c.content), tam
            except (requests.RequestException, ValueError) as e:   # pandas ve json okuma hataları da ValueError
                hata = e
            finally:
                time.sleep(SUNUCU.get(sunucu, SUNUCU["varsayilan"])["bekle_sn"])
    raise BozukVeri(f"{GENEL['deneme']} denemede alınamadı ({hata}): {tam}")


def json_al(adres, **parametre): return al(adres, parametre, json.loads)[0]


def dosya_al(adres, parametre=None, oku=None):
    """Kaydedilecek dosya: (içerik, tablo, adres). Tablo okunamıyorsa ya da satırsızsa bu da boş cevaptır, yeniden denenir."""
    (b, t), tam = al(adres, parametre, lambda b: (b, (oku or csv_oku)(b))); return b, t, tam


# ---- okuma ----
def csv_oku(b, **k):
    t = pd.read_csv(io.BytesIO(b), encoding="utf-8-sig", encoding_errors="replace", low_memory=False, **k)
    if t.empty: raise ValueError("başlık var, satır yok")
    return t


def csv_metin(b): return csv_oku(b, dtype=str, keep_default_na=False)   # bir kısmı yeniden yazılacak dosyada değerler olduğu gibi kalsın


def sekil_oku(b):
    """GeoJSON'un öznitelikleri tablo olur, geometry sütunu şeklin türünü tutar (şekli yoksa boş)."""
    t = pd.DataFrame([s["properties"] | {"geometry": (s["geometry"] or {}).get("type")} for s in json.loads(b)["features"]])
    if t.empty: raise ValueError("şekil dosyasında öğe yok")
    return t


# ---- denetim ve yazma ----
def tarih_oku(s, bicim=None):
    return pd.to_datetime(pd.to_numeric(s), unit="ms", errors="coerce") if bicim == "ms" else pd.to_datetime(s, format=bicim or "%Y-%m-%d", errors="coerce")


def ozetle(tablo, beklenen, tarih=None, tarih_sutunu=None):
    """Dosyanın özetini kod çıkarır: satır, sütunların türü ve doluluğu, verinin kendi en yeni tarihi. Sağlam değilse BozukVeri."""
    if tablo.empty: raise BozukVeri("satır yok")
    if eksik := [s for s in beklenen if s not in tablo]: raise BozukVeri(f"beklenen sütun yok: {eksik}")
    if bos := [s for s in beklenen if tablo[s].isna().all()]: raise BozukVeri(f"beklenen sütun tamamen boş: {bos}")
    en_yeni = None
    if tarih is not None:
        t = tarih.dropna(); gecmis = t[t <= pd.Timestamp.now()]
        if gecmis.empty: raise BozukVeri(f"{tarih_sutunu} sütununda geçerli tarih yok")
        en_yeni = dict(tarih=f"{gecmis.max():%Y-%m-%d}", sutun=tarih_sutunu, tarihi_okunamayan_satir=int(tarih.isna().sum()), gelecek_tarihli_satir=len(t) - len(gecmis))
    return dict(satir=len(tablo), en_yeni_veri=en_yeni, sutunlar={s: dict(tur=str(tablo[s].dtype), dolu=int(tablo[s].notna().sum())) for s in tablo})


def kaydet(kaynak, ulke, ad, icerik, tablo, adres, /, tarih=None, tarih_sutunu=None, beklenen=None, klasor=None, **ek):
    """İçeriği denetler, sağlamsa eskisinin yerine koyar ve yanına künyesini yazar. Sağlam değilse hata verir, eski dosyaya dokunmaz.
    tarih verilmezse ayardaki tarih sütunundan okunur; False ise dosyada tarih yok demektir. ek: künyeye eklenen ya da ayardakini ezen alanlar."""
    k = KAYNAK[kaynak]; yol = KOK / (klasor or k["klasor"]) / ad; kunye_yolu = yol.with_name(ad + ".kunye.json")
    beklenen = beklenen or k["beklenen"]; tarih_sutunu = tarih_sutunu or k.get("tarih_sutunu")
    if tarih is None and tarih_sutunu in tablo: tarih = tarih_oku(tablo[tarih_sutunu], k.get("tarih_bicimi"))
    ozet = ozetle(tablo, beklenen, None if tarih is False else tarih, tarih_sutunu)
    eski = json.loads(kunye_yolu.read_text(encoding="utf-8")) if yol.exists() and kunye_yolu.exists() else {}
    if ozet["satir"] < eski.get("satir", 0) * GENEL["en_az_oran"] and not azalma_kabul:
        raise BozukVeri(f"önceki dosyada {eski['satir']} satır vardı, şimdi {ozet['satir']}. Doğruysa --azalsa-da ile çalıştır")
    for s, a in k.get("sutun_aciklamasi", {}).items():
        if s in ozet["sutunlar"]: ozet["sutunlar"][s]["aciklama"] = a
    sutunlar = ozet.pop("sutunlar")
    kunye = dict(dosya=ad, kaynak=k["ad"], ulke=ulke, adres=adres, izin=k["izin"], indirme_zamani=datetime.now().astimezone().isoformat(timespec="seconds"),
                 sha256=hashlib.sha256(icerik).hexdigest(), boyut=len(icerik), **ozet, yenilenme=k["yenilenme"], birim=k["birim"],
                 bilinen_kusur=k["kusur"] + k.get("kusur_ulke", {}).get(ulke, [])) | ek | dict(sutunlar=sutunlar)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yazilacak = {yol: icerik, kunye_yolu: json.dumps(kunye, ensure_ascii=False, indent=1).encode()}
    gecici = {y: y.with_name(y.name + ".yeni") for y in yazilacak}
    try:
        for y, b in yazilacak.items(): gecici[y].write_bytes(b)
        for y, g in gecici.items(): os.replace(g, y)
    finally:
        for g in gecici.values(): g.unlink(missing_ok=True)
    return dict(yol=yol.relative_to(KOK).as_posix(), satir=kunye["satir"], en_yeni=(kunye["en_yeni_veri"] or {}).get("tarih", ""), degisti=eski.get("sha256") != kunye["sha256"])
