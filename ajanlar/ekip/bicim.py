"""Ajanların birbirine verdiği biçimler ve grafiğin son çıktısı (sınavın "ajan cevabı" biçimiyle aynı)."""
import re
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .arama import kelimeler

Yol = Literal["veri", "belge", "tanimadim"]
Konu = Literal["açlık", "su", "fiyat", "kuraklık"]
Neden = Literal["kayıtlar_olaydan_eski", "konu_veride_yok", "neden_iddiası", "gelecek_tahmini", "kapsam_dışı", "kaynak_kapsamıyor",
                "kişi_düzeyi", "kayıt_yokluğu", "yanlış_varsayım", "dönem_yok", "karşı_olgu", "kaynaklar_çelişiyor"]
Sorun = Literal["gelecek_tarih", "konum_ülke_dışında", "koordinat_yer_değiştirmiş", "birim_tutarsız", "değer_sınır_dışı",
                "sütunlar_çelişiyor", "boş_yerine_sıfır", "toplu_aktarım_tarihi", "geçersiz_kod", "çift_kayıt",
                "gözlem_tahmin_karışması", "eksik_satır", "kayıt_eski", "kayıt_yok", "kaynaklar_çelişiyor", "tek_kurum",
                "ürün_ya_da_tür_karışması"]

# Kaydın eskiliği ve yokluğu veri kusuru değil ama okuyanı yanıltır. Bozukluklar onlardan önce söylenir
BOZUKLUK_DEGIL = ("kaynaklar_çelişiyor", "toplu_aktarım_tarihi", "kayıt_yok", "kayıt_eski", "tek_kurum")


class Kati(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Uyari(Kati):
    sorun: Sorun
    konu: Konu
    yer: str = Field(min_length=3)
    aciklama: str = Field(min_length=3)


class Sorgu(Kati):
    no: int
    metin: str          # SQL ya da "belge: dosya, yer"
    sonuc: Any          # satırlar ya da alıntı


class Sayi(Kati):
    yazilis: str
    deger: float
    sorgu: int


class Kaynak(Kati):
    ad: str = Field(min_length=3)
    tarih: str | None = None


class Cevap(Kati):
    """Son çıktı. Alan adları sinav/sema.json içindeki "cevap" ile birebir."""
    id: str
    cevap: str = Field(min_length=1)
    karar: Literal["cevaplandı", "söylenemez"]
    alanlar: dict[str, Any] = {}
    soylenemez_nedeni: Neden | None = None
    yanlis_varsayim: str | None = None
    uyarilar: list[Uyari] = []
    sorgular: list[Sorgu] = []
    sayilar: list[Sayi] = []
    kaynaklar: list[Kaynak] = []

    @model_validator(mode="after")
    def _sorgular_var(self):
        eksik = {s.sorgu for s in self.sayilar} - {s.no for s in self.sorgular}
        if eksik:
            raise ValueError(f"Sayı olmayan sorguya bağlı: {sorted(eksik)}")
        return self


class AjanSonucu(Kati):
    """SQL ve belge ajanlarının ortak dönüşü. "tamam" değilse cevabı model değil kod yazar."""
    durum: Literal["tamam", "bilmiyorum", "hazir_degil"]
    aciklama: str = ""                       # "bilmiyorum" ise neden, düz cümle
    sorgular: list[Sorgu] = []
    kaynaklar: list[Kaynak] = []
    alanlar: dict[str, Any] = {}
    soylenemez_nedeni: Neden | None = None
    eksik: str = ""                          # liste tam değilse nedeni, cevaba kod ekler
    kesildi: bool = False                    # satır sınırında kesildi: bundan toplam ya da "hepsi" çıkarılamaz


# ---- istenen alanlar ----
class Alan(Kati):
    """Soruyla birlikte istenen alan. Cevaptaki "alanlar" tam olarak bu adları taşır."""
    ad: str = Field(min_length=1, max_length=80)
    aciklama: str = Field(default="", max_length=400)
    tip: Literal["", "sayı", "ad", "liste", "tarih"] = ""


def _sade(ad: str) -> str:
    return " ".join(kelimeler(ad))


def eksik_alanlar(satirlar: list[dict], istenen: list[dict]) -> list[str]:
    var = {_sade(s) for r in satirlar[:1] for s in r}
    return [a["ad"] for a in istenen if _sade(a["ad"]) not in var]


def alanlara_indir(sonuc: dict, istenen: list[dict], kesildi: bool = False) -> dict:
    """Sorgunun satırlarını istenen alanlara indirir. Sorguda olmayan ya da boş gelen alan null kalır.

    Birden çok satırda değerler aynıysa tek değer, ayrıysa satır sırasıyla liste olur.
    """
    satirlar = sonuc.get("satirlar") or ([sonuc] if sonuc else [])
    dar = []
    for r in satirlar:
        sade = {_sade(s): v for s, v in r.items()}
        dar.append([sade.get(_sade(a["ad"])) for a in istenen])
    dar = [r for i, r in enumerate(dar) if any(v is not None for v in r) and r not in dar[:i]]
    cikti = {}
    for i, a in enumerate(istenen):
        degerler = [r[i] for r in dar]
        if a.get("tip") == "liste":
            cikti[a["ad"]] = None if all(v is None for v in degerler) else degerler[0] if len(degerler) == 1 and isinstance(degerler[0], list) else degerler
        elif not degerler or kesildi and a.get("tip"):
            cikti[a["ad"]] = None                   # yarım listeden tek değer çıkarılamaz
        else:
            cikti[a["ad"]] = degerler[0] if all(v == degerler[0] for v in degerler) else degerler
    return cikti


def _yapraklar(d: Any) -> list:
    if isinstance(d, dict):
        d = list(d.values())
    return [y for x in d for y in _yapraklar(x)] if isinstance(d, (list, tuple)) else [d]


def tipe_uyar(v: Any, tip: str) -> bool:
    """Değer istenen türden mi. Boş değer ve türü yazılmamış alan her zaman uyar."""
    def tek(y):
        sayi = isinstance(y, (int, float, Decimal)) and not isinstance(y, bool)
        return y is None or {"sayı": sayi, "tarih": isinstance(y, str) and bool(re.fullmatch(r"\d{4}-\d\d(-\d\d)?", y)), "ad": isinstance(y, str)}.get(tip, True)
    return all(tek(y) for y in _yapraklar(v))


def alan_kapisi(alanlar: dict, sorgular: list[Sorgu]) -> dict:
    """Kod kapısı: sorgu sonucunda aynen bulunmayan değer cevaba geçmez, yerine null konur."""
    kanit = [(type(y) is bool, y) for q in sorgular for y in _yapraklar(q.sonuc)]
    return {ad: v if all(y is None or (type(y) is bool, y) in kanit for y in _yapraklar(v)) else None for ad, v in alanlar.items()}


# ---- sayıyı kod bağlar, model değil ----
_SAYI = re.compile(r"\d+(?:[.,]\d+)*")


def _degerler(yazi: str) -> set[float]:
    """1.234,5 ile 1,234.5 aynı olabilir: olası bütün okumalar."""
    olasi = set()
    for ondalik, binlik in ((",", "."), (".", ",")):
        try:
            olasi.add(float(yazi.replace(binlik, "").replace(ondalik, ".")))
        except ValueError:
            pass
    return olasi


def _icindeki(deger: Any) -> dict[float, float]:
    """Kanıttaki sayılar: mutlak değer ve işaretiyle aslı (metinde "eksi 1,5" yazılabilir)."""
    if isinstance(deger, bool) or deger is None:
        return {}
    if isinstance(deger, (int, float, Decimal)):
        return {abs(float(deger)): float(deger)}
    if isinstance(deger, dict):
        deger = list(deger.values())
    if isinstance(deger, (list, tuple)):
        return {a: b for d in deger for a, b in _icindeki(d).items()}
    return {d: d for y in _SAYI.findall(str(deger)) for d in _degerler(y)}


def sayilari_bagla(metin: str, sorgular: list[Sorgu]) -> tuple[list[Sayi], list[str]]:
    """Metindeki her sayıyı geldiği sorguya bağlar. İkinci liste hiçbir sorguda bulunmayanlar."""
    bagli, bagsiz = [], []
    kanit = [(s.no, _icindeki(s.sonuc)) for s in sorgular] + [(s.no, _icindeki(s.metin)) for s in sorgular]
    for yazi in dict.fromkeys(_SAYI.findall(metin)):
        eslesme = next(((no, k[d]) for no, k in kanit for d in sorted(_degerler(yazi)) if d in k), None)
        if eslesme:
            bagli.append(Sayi(yazilis=yazi, deger=eslesme[1], sorgu=eslesme[0]))
        else:
            bagsiz.append(yazi)
    return bagli, bagsiz
