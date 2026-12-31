"""Belge dizinini kurar: belge/metin altındaki bölümleri anlam vektörüne çevirip belge/dizin.json'a yazar.

Metin ya da gömme modeli değişince bir kez çalıştırılır: .venv-ajan\\Scripts\\python belge_dizini_kur.py
Ajan sürecinden ayrıdır, çünkü ajan proje içine yazamaz.
"""
import json
import sys

from ekip import arama, belge, kapi
from ekip.ayar import ayar
from ekip.model import ModelKapali


def ana() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    yazilar = belge.metinler()
    if not yazilar:
        print("DURDU: belge/metin boş. Belgeyi kendin indirip eklersin, nasıl olduğu belge/izinler.txt içinde.")
        return 2
    parcalar = [p for y in yazilar for p in arama.parcala(y)]
    try:
        vektorler = belge.gom([p.gomulen for p in parcalar])
    except ModelKapali as h:
        print(f"DURDU: {h}")
        return 2
    dizin = {"model": ayar()["belge"]["gomme"], "imza": belge.imza(yazilar), "vektorler": [[round(x, 6) for x in v] for v in vektorler]}
    (kapi.KOK / arama.DIZIN).write_text(json.dumps(dizin), encoding="utf-8")
    print(f"{len(yazilar)} belge, {len(parcalar)} bölüm: {arama.DIZIN}")
    return 0


if __name__ == "__main__":
    sys.exit(ana())
