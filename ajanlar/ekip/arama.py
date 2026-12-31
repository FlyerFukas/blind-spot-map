"""Belge aramasının modelsiz kısmı: kelime araması, iki sıranın birleşmesi ve "bu bölüm cevap olabilir mi" kapısı.

Belgeler İngilizce, sorular Türkçe. Kelime tarafını belge/sozluk.toml bağlar, anlam tarafını çok dilli gömme modeli.
Metin dosyasının biçimi: künye satırları (ad, tarih...), sonra "[yer | başlık]" ve altında her satırda belgeden bir cümle.
"""
import hashlib
import math
import re
import tomllib
import unicodedata
from dataclasses import dataclass, field

KLASOR = "ajanlar/belge"
METIN, SOZLUK, DIZIN = f"{KLASOR}/metin", f"{KLASOR}/sozluk.toml", f"{KLASOR}/dizin.json"
RRF = 60
_DUZ = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_RAKAM = re.compile(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten)\b", re.I)


@dataclass(frozen=True)
class Parca:
    kaynak: str
    tarih: str | None
    yer: str
    baslik: str
    cumleler: tuple[str, ...]

    @property
    def metin(self) -> str:
        return "\n".join(self.cumleler)

    @property
    def gomulen(self) -> str:
        return f"{self.baslik}\n{self.metin}"


def kelimeler(metin: str) -> list[str]:
    m = unicodedata.normalize("NFC", metin).replace("İ", "i").replace("I", "ı").lower().translate(_DUZ)
    return re.findall(r"[a-z0-9]+", re.sub(r"['’][a-z]+", "", m))


def parcala(yazi: str) -> list[Parca]:
    bas, *bolumler = re.split(r"^\[(.+?)\]\n", yazi, flags=re.M)
    kunye = dict(s.split(": ", 1) for s in bas.splitlines() if ": " in s)
    parcalar = []
    for etiket, govde in zip(bolumler[::2], bolumler[1::2]):
        yer, baslik = etiket.split(" | ", 1)
        parcalar.append(Parca(kunye["ad"], kunye.get("tarih"), yer, baslik, tuple(s for s in govde.splitlines() if s.strip())))
    return parcalar


def imza(metinler: list[str]) -> str:
    """Metinler değişince dizin eskir, bunu imza gösterir."""
    return hashlib.sha256("\0".join(metinler).encode()).hexdigest()


# ---- sözlük ----
Kalip = tuple[str, ...]


def _kaliplar(yazi: str) -> list[Kalip]:
    return sorted((tuple(k.split()) for k in yazi.split(",") if k.strip()), key=len, reverse=True)


def _uyar(kelime: str, kalip: str) -> bool:
    return kelime.startswith(kalip[:-1]) if kalip.endswith("*") else kelime == kalip


def bul(dizi: list[str], kalip: Kalip) -> int:
    """Kalıbın dizide başladığı yer, yoksa -1."""
    return next((i for i in range(len(dizi) - len(kalip) + 1) if all(_uyar(dizi[i + j], k) for j, k in enumerate(kalip))), -1)


@dataclass
class Sozluk:
    kavramlar: list[tuple[str, Kalip, list[Kalip]]]      # ad, Türkçe kalıp, İngilizce kalıplar. Uzun kalıp başta
    bos: list[str]
    alinmadi: list[tuple[list[Kalip], str]]

    @classmethod
    def oku(cls, yazi: str) -> "Sozluk":
        t = tomllib.loads(yazi)
        k = [(ad, kalip, _kaliplar(en)) for ad, (tr, en) in t["kavram"].items() for kalip in _kaliplar(tr)]
        return cls(sorted(k, key=lambda x: -len(x[1])), t["bos"]["kelime"].split(), [(_kaliplar(k), n) for k, n in t["alinmadi"].values()])


@dataclass
class Soru:
    kavramlar: dict[str, tuple[str, list[Kalip]]] = field(default_factory=dict)     # ad: sorudaki yazılışı, İngilizce kalıplar
    kesin: list[str] = field(default_factory=list)        # sözlükte olmayan özel ad, kısaltma ve sayılar: bölümde aynen aranır
    bilinmeyen: list[str] = field(default_factory=list)   # sözlükte olmayan öteki kelimeler: kararı kod veremez
    sayi_ister: bool = False


def coz(soru: str, s: Sozluk) -> Soru:
    sonuc, yazilis = Soru(), re.findall(r"[^\W_]+(?:['’]\w+)?", unicodedata.normalize("NFC", soru))
    dizi = ["".join(kelimeler(y)) for y in yazilis]
    sonuc.sayi_ister = any(k.startswith("kac") for k in dizi) or bul(dizi, ("ne", "kadar")) >= 0
    for ad, kalip, en in s.kavramlar:
        while (i := bul(dizi, kalip)) >= 0:
            sonuc.kavramlar.setdefault(ad, (" ".join(yazilis[i:i + len(kalip)]), en))
            dizi[i:i + len(kalip)] = [""] * len(kalip)      # yeri boş kalır, uzaktaki kelimeler yan yana gelmesin
    for i, (k, y) in enumerate(zip(dizi, yazilis)):
        buyuk = 0 if soru.isupper() else sum(h.isupper() for h in y)
        if any(h.isdigit() for h in k) or k and (buyuk > 1 or i and y[0].isupper() and buyuk):
            sonuc.kesin.append(k)
        elif len(k) > 1 and not any(_uyar(k, b) for b in s.bos):
            sonuc.bilinmeyen.append(k)
    return sonuc


# ---- kapı ----
def eksikler(soru: Soru, metin: str, nerede: str) -> list[str]:
    """Sorunun metinde karşılığı olmayan parçaları. Boşsa metin cevap olabilir, doluysa olamaz.

    nerede: bölümün başlığı ve belgenin adı. Kavram orada da geçebilir, ama istenen sayı metnin kendisinde olmalı.
    """
    dizi = kelimeler(f"{metin}\n{nerede}")
    eksik = [yazi for yazi, en in soru.kavramlar.values() if all(bul(dizi, k) < 0 for k in en)]
    eksik += [k for k in soru.kesin if k not in dizi]
    if soru.sayi_ister and not _RAKAM.search(metin):
        eksik.append("sayı")
    return eksik


# ---- iki arama ve birleşmesi ----
def kelime_puani(soru: Soru, parcalar: list[Parca], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """BM25. Aranan şey tek tek kelime değil kavramdır: kuyu, "well" ya da "borehole" görülünce bulunmuş sayılır."""
    diziler = [kelimeler(p.gomulen) for p in parcalar]
    ort = sum(map(len, diziler)) / len(diziler)
    aranan = [en for _, en in soru.kavramlar.values()] + [[(k,)] for k in soru.kesin] + [[(k[:5] + "*",)] for k in soru.bilinmeyen]
    puan = [0.0] * len(parcalar)
    for kaliplar in aranan:
        sayi = [sum(all(_uyar(d[i + j], w) for j, w in enumerate(k)) for k in kaliplar for i in range(len(d) - len(k) + 1)) for d in diziler]
        gecen = sum(n > 0 for n in sayi)
        idf = math.log(1 + (len(parcalar) - gecen + 0.5) / (gecen + 0.5))
        for i, n in enumerate(sayi):
            puan[i] += idf * n * (k1 + 1) / (n + k1 * (1 - b + b * len(diziler[i]) / ort))
    return puan


def benzerlik(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b) or 1)


def birlestir(*puanlar: list[float]) -> list[int]:
    """Puanları değil sıraları toplar (RRF). Sıfır puan o aramada bulunamadı demektir."""
    toplam = [0.0] * len(puanlar[0])
    for p in puanlar:
        for sira, i in enumerate(sorted((i for i, x in enumerate(p) if x > 0), key=lambda i: -p[i]), 1):
            toplam[i] += 1 / (RRF + sira)
    return sorted((i for i, x in enumerate(toplam) if x > 0), key=lambda i: -toplam[i])
