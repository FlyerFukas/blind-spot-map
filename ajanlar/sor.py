"""Tek komutla soru: .\\sor.bat "Turkana'da son su kaydı ne zaman?"

Taslak gösterilir, "evet" yazılırsa cevap cikti/onayli_cevaplar.jsonl dosyasına konur. Başka her yanıt "hayır"dır.
"""
import argparse
import sys

from ekip import kapi

kapi.kilitle()          # öteki modüllerden önce

from ekip.akis import soru_sor  # noqa: E402
from ekip.model import BicimHatasi, ModelKapali  # noqa: E402
from ekip.olcum import SinirAsildi  # noqa: E402
from ekip.vt import VtKapali  # noqa: E402


def onay_iste(t: dict) -> str:
    c = t["cevap"]
    print(f"\nTASLAK (onaylanmadı)\n{c['cevap']}")
    for u in c["uyarilar"]:
        print(f"Uyarı: {u['yer']}, {u['konu']}: {u['aciklama']}")
    for k in c["kaynaklar"]:
        print(f"Kaynak: {k['ad']} ({k['tarih'] or 'tarihi bilinmiyor'})")
    if t["elestiri"]:
        print(f"Eleştirmenin giderilmeyen itirazı: {t['elestiri']}")
    try:
        return input("\nBu cevap çıktıya konsun mu? (evet / hayır): ")
    except EOFError:
        return "hayır"


def ana() -> int:
    for akis in (sys.stdin, sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Kör nokta haritasına soru sor")
    p.add_argument("soru")
    p.add_argument("--no", help="sorunun numarası, çıktıda id olur")
    a = p.parse_args()
    try:
        s = soru_sor(a.soru, onay_iste, a.no)
    except (ModelKapali, VtKapali, SinirAsildi, BicimHatasi, ValueError) as h:
        print(f"DURDU: {h}", file=sys.stderr)
        return 2
    print("\n" + (f"Onaylandı, eklendi: {kapi.CIKTI / kapi.YAYIN_DOSYASI}" if s["yayinlandi"] else "Reddedildi. Cevap hiçbir yere konmadı."))
    print(f"Yol: {s['yol']} | eleştirmen {s['tur']} tur | {s['sure_sn']} sn | token {s['token_giris']} + {s['token_cikis']} | "
          f"araç {s['arac_cagri']} çağrı, {s['arac_dolu']} dolu")
    return 0


if __name__ == "__main__":
    sys.exit(ana())
