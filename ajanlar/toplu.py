"""Toplu çıkış: bir dosyadaki soruları sırayla sorar, cevapları ajanlar/toplu/<ad>.json dosyasına yazar.

  .\\toplu.bat sorular.json [--vt kornokta] [--ad deneme]

Soru dosyası: [{"id": "1", "soru": "...", "alanlar": ["bolge_sayisi", {"ad": "ay", "aciklama": "gözlem ayı"}]}]. alanlar isteğe bağlı: verilirse
cevabın "alanlar" bölümü tam olarak bu adları taşır. Başka anahtar varsa okunmaz, modele ulaşmaz. sinav/ içindeki dosya açılmaz.
İnsan onayı beklemez, o yüzden yayın da yapamaz: akışta onay ve yayın adımı yoktur, onay defterine bir şey yazılmaz.
Her cevap bitince yazılır. Yarıda kalırsa aynı komut kaldığı yerden sürer. Cevabı alınamayan soru dosyaya konmaz,
nedeni <ad>.durum.json dosyasına yazılır ve komut yeniden çalışınca bir daha denenir.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime

from ekip import kapi

kapi.kilitle()          # öteki modüllerden önce

from ekip.akis import soru_sor  # noqa: E402
from ekip.ayar import ayar  # noqa: E402
from ekip.model import ModelKapali  # noqa: E402
from ekip.vt import VtKapali  # noqa: E402


def imza(soru: str, alanlar: list[dict]) -> str:
    return hashlib.sha256((soru + (json.dumps(alanlar, ensure_ascii=False) if alanlar else "")).encode()).hexdigest()[:16]


def toplu_sor(dosya, vt_adi: str | None = None, ad: str = "cevaplar", sorucu=soru_sor, yaz=print) -> dict:
    """Biten, hata veren ve atlanan soru sayısını döner."""
    sorular = kapi.soru_dosyasi(dosya)
    vt_adi = vt_adi or ayar()["veritabani"]["ad"]
    durum = kapi.toplu_oku(f"{ad}.durum") or {"vt": vt_adi, "sorular": {}, "hatalar": {}}
    if durum["vt"] != vt_adi:
        raise ValueError(f"{ad} dosyası {durum['vt']} veritabanıyla başlamış. {vt_adi} için --ad ile başka ad ver")
    eski = {c["id"]: c for c in kapi.toplu_oku(ad) or [] if durum["sorular"].get(c["id"], {}).get("imza") is not None}
    cevaplar = {no: eski[no] for no, soru, alanlar in sorular if no in eski and durum["sorular"][no]["imza"] == imza(soru, alanlar)}
    atlanan, ust_uste = len(cevaplar), 0
    if atlanan:
        yaz(f"{atlanan} soru önceden cevaplanmış, kalan {len(sorular) - atlanan}")
    for i, (no, soru, alanlar) in enumerate(sorular, 1):
        if no in cevaplar:
            continue
        try:
            s = sorucu(soru, None, no, vt_adi=vt_adi, alanlar=alanlar)
        except Exception as h:                       # tek sorunun hatası ötekileri durdurmaz
            durum["hatalar"][no] = {"zaman": datetime.now().isoformat(timespec="seconds"), "hata": f"{type(h).__name__}: {h}"}
            kapi.toplu_yaz(f"{ad}.durum", durum)
            yaz(f"[{i}/{len(sorular)}] {no}: HATA {type(h).__name__}: {h}")
            ust_uste = ust_uste + 1 if isinstance(h, (ModelKapali, VtKapali)) else 0
            if ust_uste == 3:
                yaz("Model ya da veritabanı üç soruda üst üste kapalı, duruyorum. Açıp aynı komutu yeniden ver.")
                break
            continue
        ust_uste = 0
        cevaplar[no] = s["cevap"]
        durum["hatalar"].pop(no, None)
        durum["sorular"][no] = {"imza": imza(soru, alanlar), "kosu": s["kosu"], "yol": s["yol"], "elestiri": s["elestiri"], "sure_sn": s["sure_sn"],
                                "token": s["token_giris"] + s["token_cikis"], "model_cagri": s["model_cagri"]}
        kapi.toplu_yaz(f"{ad}.durum", durum)         # önce durum: cevap yazılamadan kesilirse soru yeniden sorulur
        kapi.toplu_yaz(ad, [cevaplar[n] for n, *_ in sorular if n in cevaplar])
        yaz(f"[{i}/{len(sorular)}] {no}: {s['cevap']['karar']}, {s['sure_sn']} sn")
    return {"cevap": len(cevaplar), "atlanan": atlanan, "hatali": [n for n, *_ in sorular if n not in cevaplar]}


def ana() -> int:
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Dosyadaki soruları sorar, cevapları yerel dosyaya yazar. Yayın yapmaz.")
    p.add_argument("dosya", help="soru dosyası (.json), sinav/ dışında")
    p.add_argument("--vt", help="veritabanı adı")
    p.add_argument("--ad", default="cevaplar", help="cevap dosyasının adı, ajanlar/toplu içinde")
    a = p.parse_args()
    try:
        s = toplu_sor(a.dosya, a.vt, a.ad, yaz=lambda m: print(m, flush=True))
    except (ValueError, OSError) as h:
        print(f"DURDU: {h}", file=sys.stderr)
        return 2
    print(f"{s['cevap']} cevap: {kapi.TOPLU / (a.ad + '.json')}" + (f" | cevapsız: {', '.join(s['hatali'])}" if s["hatali"] else ""))
    return 1 if s["hatali"] else 0


if __name__ == "__main__":
    sys.exit(ana())
