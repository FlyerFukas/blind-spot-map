"""Eleştirmen. En çok iki kez bakar, sayaç durumdadır. Sayıyı kod denetler, modele yalnız yargı isteyen kısım sorulur."""
import json

from pydantic import BaseModel, Field

from .bicim import AjanSonucu, sayilari_bagla
from .durum import Durum, Ortam
from .model import BicimHatasi
from .yazar import butun_sorgular, degeri_soyluyor, kanit_metni


class Elestiri(BaseModel):
    itiraz: str = Field(max_length=400)
    yeterli: bool


YENIDEN_YAZMA_SN = 60

TALIMAT = """Bir taslak cevabı okuyorsun. Yalnız şu dört şeye bak:
1. Taslak soruya gerçekten cevap veriyor mu? Soruyu geri yazmak ya da başka şey anlatmak cevap değildir. Kanıt yetmediğinde "bilmiyoruz" demek geçerli cevaptır.
2. Kanıtın söylemediği bir neden, tahmin ya da genelleme var mı?
3. Kayıt olmamasını "su yok" ya da "sorun yok" diye mi anlatıyor?
4. Kanıt listenin eksik olduğunu söylüyorsa taslak onu tam liste ya da toplam gibi mi sunuyor?
Verinin yaşı ve bozukluk uyarıları cevabın altına ayrıca ekleniyor, taslakta olmamaları kusur değildir.
Kanıtı doğru say. Sayıların doğruluğuna ve kaynağın güvenilirliğine bakma, onları başka bir adım denetliyor. Üslup için itiraz etme.
Dördünde de sorun yoksa yeterli=true ve itiraz boş. Sorun varsa yeterli=false ve itiraz alanına neyin düzeltileceğini en çok iki kısa cümleyle yaz."""


def elestir(d: Durum, ortam: Ortam) -> dict:
    tur = d.get("tur", 0) + 1
    _, bagsiz = sayilari_bagla(d["taslak"], butun_sorgular(d))
    if bagsiz:
        return {"tur": tur, "elestiri": f"Şu sayılar kanıtta yok, çıkar: {', '.join(bagsiz)}."}
    s = AjanSonucu(**d["sonuc"])
    if not degeri_soyluyor(d["taslak"], s):
        return {"tur": tur, "elestiri": f"Kanıtta değer var, cevabı ondan yaz: {json.dumps(s.alanlar, ensure_ascii=False, default=str)[:300]}"}
    try:
        e = ortam.model.sor("elestirmen", TALIMAT, f"{kanit_metni(d)}\n\nTASLAK:\n{d['taslak']}", Elestiri)
    except BicimHatasi:
        return {"tur": tur, "elestiri": "Eleştirmen okunur bir cevap veremedi, taslağa kendin bak."}
    return {"tur": tur, "elestiri": "" if e.yeterli else e.itiraz or "Eleştirmen yetersiz buldu, nedenini yazmadı."}


def sonraki(d: Durum, ortam: Ortam) -> str:
    """İtiraz varsa ve tur kaldıysa yeniden yazılır. Son turda kalan itiraz onaylayan insana gösterilir."""
    if ortam.olcum.kalan() < YENIDEN_YAZMA_SN:
        return "cevapla"                    # yeniden yazmaya süre yetmez: eldeki taslak itirazıyla birlikte verilir, soru cevapsız kalmaz
    return "yazar" if d["elestiri"] and d["tur"] < ortam.ayar["sinir"]["elestirmen_tur"] else "cevapla"
