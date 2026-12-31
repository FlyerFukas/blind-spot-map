"""Veritabanı: bağlantı, sorguyu çalıştırma ve kayıt, modele verilecek şema tarifi, sorudaki yer ve ürün adları.

Bağlantı yalnız bu bilgisayardaki sunucuya ve salt okunur kornokta_ajan kullanıcısıyla kurulur, ikisi de ayar değildir.
Parola yalnız bağlantı anında okunur: kayda, hataya ya da modele geçmez.
"""
import difflib
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

import psycopg
from sqlglot import exp
from psycopg.rows import dict_row

from . import kapi
from .arama import kelimeler
from .ayar import ulkeler
from .bicim import Kaynak
from .sqlkapi import SqlReddi, Temiz, denetle

ADRES, PORT, KULLANICI = "127.0.0.1", 5439, "kornokta_ajan"
YER_SUTUNU = ("il", "ilce", "yore", "ara_birim", "pazar", "ust_alan", "alan", "bolge_adi")
KONULAR = ("açlık", "su", "fiyat", "kuraklık")
KAYNAKLAR = ("WPdx", "GRID3", "WFP", "FEWS NET", "IPC", "Kağıttaki Orman iklim")


class VtHatasi(RuntimeError):
    """Sorgu çalışmadı. Mesaj modele geri verilir."""


class VtKapali(RuntimeError):
    """Veritabanına bağlanılamadı. Soru durur."""


@dataclass
class Sonuc:
    satirlar: list[dict]
    kesildi: bool = False           # sınırdan çok satır vardı, kalanı alınmadı
    sql: str = ""                   # gerçekten çalışan metin
    temiz: Temiz | None = None
    toplam: int | None = None       # sorgudaki LIMIT listeyi kısalttıysa LIMIT olmasa kaç satır dönerdi


def yalin(d):
    """JSON'a girecek değer: ondalık sayıya, tarih YYYY-AA-GG yazısına çevrilir. Boş boş kalır."""
    if isinstance(d, Decimal):
        return int(d) if d == d.to_integral_value() else float(d)
    if isinstance(d, (date, datetime)):
        return d.isoformat()[:10]
    if isinstance(d, (list, tuple)):
        return [yalin(x) for x in d]
    return d if d is None or isinstance(d, (bool, int, float, str)) else str(d)


def yazi(s: str) -> str:
    """SQL içine konacak yazı değeri."""
    return "'" + s.replace("'", "''") + "'"


class Vt:
    """Bir sorunun veritabanı bağlantısı."""

    def __init__(self, ad: str, kosu: str = "", sorgu_sn: float = 15):
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,60}", ad):
            raise ValueError(f"Geçersiz veritabanı adı: {ad}")
        self.ad, self.kosu, self.sorgu_sn = ad, kosu, sorgu_sn
        self._c = None
        self._degerler: dict[tuple[str, str], list[str]] = {}

    def _baglan(self):
        try:
            self._c = psycopg.connect(host=ADRES, port=PORT, dbname=self.ad, user=KULLANICI, password=kapi.ajan_parolasi(), autocommit=True,
                                      connect_timeout=10, row_factory=dict_row, options="-c default_transaction_read_only=on")
        except FileNotFoundError:
            raise VtKapali("Veritabanı kurulu değil. Önce depo kökünde: python -X utf8 kod/veritabani/kur.py") from None
        except psycopg.OperationalError as h:
            neden = "veritabanı yok ya da bu kullanıcıya kapalı" if "does not exist" in str(h) or "permission denied" in str(h) else "sunucu cevap vermiyor"
            raise VtKapali(f"{self.ad} veritabanına bağlanılamadı ({ADRES}:{PORT}), {neden}") from None

    def kapat(self):
        if self._c is not None:
            self._c.close()
            self._c = None

    def _cek(self, sql: str, en_cok: int, sure: float) -> tuple[list[dict], bool]:
        for deneme in (1, 2):
            if self._c is None or self._c.closed:
                self._baglan()
            try:
                with self._c.cursor() as cur:
                    cur.execute(f"SET statement_timeout = {max(100, int(min(sure, self.sorgu_sn) * 1000))}")
                    cur.execute(sql)                      # parametre yok: % işareti olduğu gibi kalır
                    satirlar = cur.fetchmany(en_cok + 1)
                return [{k: yalin(v) for k, v in s.items()} for s in satirlar[:en_cok]], len(satirlar) > en_cok
            except psycopg.errors.QueryCanceled:
                raise VtHatasi(f"Sorgu {self.sorgu_sn:g} saniyede bitmedi, daha basit yaz") from None
            except (psycopg.OperationalError, psycopg.InterfaceError):
                self.kapat()                              # yeniden kurulum açık bağlantıları kapatır, bir kez daha denenir
                if deneme == 2:
                    raise VtKapali(f"{self.ad} veritabanı bağlantısı koptu") from None
            except psycopg.Error as h:
                ipucu = f" ({h.diag.message_hint})" if h.diag.message_hint else ""
                raise VtHatasi(f"{h.diag.message_primary or type(h).__name__}{ipucu}") from None

    def calistir(self, sql: str, kim: str, satir: int = 200, sure: float = 30) -> Sonuc:
        """Tek geçit: kapıdan geçir, çalıştır, kaydet. Reddedilen ve hata veren SQL de kayit/sql.jsonl'e yazılır."""
        kayit = {"zaman": datetime.now().isoformat(timespec="seconds"), "kosu": self.kosu, "vt": self.ad, "kim": kim, "yazilan": sql,
                 "calisan": None, "karar": "çalıştı", "neden": None, "satir": 0, "kesildi": False}
        t = time.monotonic()
        try:
            temiz = denetle(sql)
            if kim == "model":
                self._yazilari_duzelt(temiz)
                temiz.eslik_ekle()
            metin = temiz.esitleriyle() if kim == "model" else temiz.metin
            kayit["calisan"] = metin
            # Satır sınırı sorgunun dışına konur: sıralama korunur, sunucu fazlasını yollamaz
            satirlar, kesildi = self._cek(f"SELECT * FROM ({metin}) AS sorgu LIMIT {satir + 1}", satir, sure)
            s = Sonuc(satirlar, kesildi, metin, temiz)
            if kim == "model" and (kesildi or temiz.sinir and len(satirlar) >= temiz.sinir):
                toplam = self._cek(temiz.sinirsiz_say(), 1, sure)[0][0]["toplam"]
                s.toplam = toplam if toplam > len(satirlar) else None
            kayit.update(satir=len(satirlar), kesildi=kesildi)
            return s
        except SqlReddi as h:
            kayit.update(karar="reddedildi", neden=str(h))
            raise
        except (VtHatasi, VtKapali) as h:
            kayit.update(karar="hata", neden=str(h))
            raise
        finally:
            kayit["sn"] = round(time.monotonic() - t, 2)
            kapi.kaydet("sql", kayit)

    # ---- yazı değerleri: 'turkana' ile 'Turkana' ----
    def degerler(self, gorunum: str, sutun: str) -> list[str]:
        k = (gorunum, sutun)
        if k not in self._degerler:
            satirlar, _ = self._cek(f'SELECT DISTINCT "{sutun}" AS d FROM hazir.{gorunum} WHERE "{sutun}" IS NOT NULL', 20000, self.sorgu_sn)
            self._degerler[k] = [s["d"] for s in satirlar]
        return self._degerler[k]

    def _taninan(self, sutun: str) -> list[str]:
        """Görünümde geçmese de var olduğu bilinen adlar."""
        if sutun == "ulke":
            return list(ulkeler().values())
        if sutun == "kaynak":
            return list(KAYNAKLAR)
        return self.degerler("bolge_ozet", sutun) if sutun in ("il", "ilce", "yore") and sutun in sema(self).get("bolge_ozet", {}) else []

    def _yazilari_duzelt(self, t: Temiz):
        """Sorgudaki yazı verinin yazışıyla aynı değilse düzeltir, veride hiç yoksa reddeder. Yoksa yanlış yazım "sıfır kayıt" diye okunurdu."""
        yapi = sema(self)
        for sutun, dugum in t.esitlikler():
            yerler = [g for g in t.gorunumler if yapi.get(g, {}).get(sutun, ("",))[0] == "text"]
            if not yerler:
                continue
            hepsi = {d for g in yerler for d in self.degerler(g, sutun)}
            deger = dugum.name
            if deger in hepsi:
                continue
            ayni = [d for d in hepsi if kelimeler(d) == kelimeler(deger)]
            if len(ayni) == 1:
                dugum.set("this", ayni[0])
                continue
            # Ad doğru ama bu görünümde satırı yok (kaynağın verisi alınmamış olabilir): sorgu çalışır, boş döner, "kayıt yok" denir
            taninan = [d for d in self._taninan(sutun) if kelimeler(d) == kelimeler(deger)]
            if len(taninan) == 1:
                dugum.set("this", taninan[0])
                continue
            # Ad doğru, sütun yanlış: il = 'Asayta' yazılmış ama Asayta bir pazar
            asil = {(r["sutun"], r["ad"]) for r in _yer_adlari(self) if kelimeler(r["ad"]) == kelimeler(deger) and all(r["sutun"] in yapi.get(g, {}) for g in yerler)} if sutun in YER_SUTUNU else set()
            if len(asil) == 1:
                (dogru, ad), = asil
                if len(t.gorunumler) == 1 and isinstance(dugum.parent, exp.EQ):
                    dugum.parent.find(exp.Column).set("this", exp.to_identifier(dogru))
                    dugum.set("this", ad)
                    continue
                raise SqlReddi(f"'{deger}' bir {sutun} adı değil. {dogru} = {yazi(ad)} yaz")
            yakin = difflib.get_close_matches(deger, hepsi, 6, 0.5) if len(hepsi) > 12 else sorted(hepsi)
            raise SqlReddi(f"{sutun} sütununda '{deger}' değeri yok. " + (f"Olanlar: {', '.join(yakin)}" if yakin else "Yakını da yok, sütunu değiştir"))


# ---- modele verilecek şema, veritabanının kendi sözlüğünden ----
def sema(vt: Vt) -> dict[str, dict[str, tuple[str, str]]]:
    """{görünüm: {sütun: (tür, açıklama)}}. "" anahtarı görünümün kendi açıklaması."""
    if not hasattr(vt, "_sema"):
        s = vt.calistir("SELECT gorunum, sutun, tur, aciklama FROM hazir.sozluk ORDER BY gorunum, sira", "şema", 1000)
        vt._sema = {}
        for r in s.satirlar:
            vt._sema.setdefault(r["gorunum"], {})[r["sutun"] or ""] = (r["tur"] or "", r["aciklama"] or "")
    return vt._sema


ORTAK = ("bolge_no", "ulke", "il", "ilce", "yore", "bolge_adi", "gecim_kusagi")
KONU_SUTUNU = {"açlık": ("aclik", "kriz", "yardim", "gozlem", "tahmin"), "su": ("su_",), "fiyat": ("fiyat",), "kuraklık": ("kuraklik", "spei")}
KONU_GORUNUMU = {"açlık": ("ipc_aclik",), "su": ("su_kaydi",), "fiyat": ("pazar_fiyati", "su_fiyati"), "kuraklık": ("kuraklik_aylik",)}


def sutun_konusu(sutun: str) -> str | None:
    """bolge_ozet'in sütunu hangi konuya ait."""
    return next((k for k, onler in KONU_SUTUNU.items() if sutun.startswith(onler)), None)


# Modele gitmeyen sütunlar: iç numara, yayın izni gibi soruya cevap olmayanlar. Kapı bunları yasaklamaz, yalnız tarifte yer kaplamazlar
GIZLE = {"indirme_gunu", "pazar_no", "sinir_notu", "izin", "su_izin", "fiyat_izin", "su_yasi_izni_acik", "su_son_tarih_izni_acik", "fiyat_son_bilinen_ay", "fiyat_notu", "ulke_kodu",
         "aclik_hali", "kuraklik_hali", "iklim_ilcesi_sayisi", "satis_birimi", "gecim_kusagi", "alan_payi", "neden"}


def _kisa(aciklama: str) -> str:
    """Tarifin ilk cümlesi. Asıl uyarılar zaten TALIMAT kurallarında."""
    return re.split(r"(?<=[a-zçğıöşü)])\. ", aciklama, maxsplit=1)[0].rstrip(".")


def sema_metni(vt: Vt, konular: list[str]) -> str:
    """Yalnız sorunun konusundaki görünümler ve sütunlar: küçük model uzun listede kayboluyor, uzun tarif de yavaşlatıyor."""
    yapi, konular = sema(vt), konular or list(KONULAR)
    secilen = ["bolge_ozet", *(g for k in KONULAR if k in konular for g in KONU_GORUNUMU[k]), "kaynak_durumu"]
    parca = []
    for g in dict.fromkeys(secilen):
        s = yapi.get(g)
        if not s:
            continue
        parca.append(f"\nhazir.{g}: {_kisa(s.get('', ('', ''))[1])}")
        for ad, (tur, aciklama) in s.items():
            konu = sutun_konusu(ad) if g == "bolge_ozet" else None
            if not ad or konu and konu not in konular or g == "bolge_ozet" and not konu and ad not in ORTAK or ad in GIZLE:
                continue
            parca.append(f"  {ad} {tur}" + ("" if ad in ("bolge_no", "ulke", "il", "ilce", "kaynak", "para", "ay") and g != "bolge_ozet" else f": {_kisa(aciklama)}"))
    return "\n".join(parca).strip()


def olcu_gunu(vt: Vt) -> str:
    if not hasattr(vt, "_olcu"):
        s = vt.calistir("SELECT max(olcu_gunu) AS olcu_gunu FROM hazir.kaynak_durumu", "şema")
        vt._olcu = s.satirlar[0]["olcu_gunu"] or date.today().isoformat()
    return vt._olcu


# ---- sorudaki yer ----
@dataclass
class Yer:
    ad: str
    sutun: str              # il, ilce, yore, ara_birim, pazar, ust_alan, alan
    ulkeler: list[str]

    def kosul(self) -> str:
        return f"{self.sutun} = {yazi(self.ad)}"


@dataclass
class Kapsam:
    """Sorunun yeri: kod bulur, model tahmin etmez."""
    ulkeler: list[str] = field(default_factory=list)            # Türkçe adlar
    yerler: list[Yer] = field(default_factory=list)
    bilinmeyen: list[str] = field(default_factory=list)         # özel ad gibi duran ama veride olmayan
    urunler: list[str] = field(default_factory=list)            # verideki İngilizce adlar
    urun_yok: bool = False                                      # ürün soruldu ama bu yerde hiç fiyatı yok

    @property
    def yazi(self) -> str:
        return ", ".join(y.ad for y in self.yerler) or ", ".join(self.ulkeler) or "beş ülke"


# İngilizce ürün adının geçtiği yerler. Model Türkçe adı veride bulamıyor
URUN = {"misir": "maize", "bugday": "wheat", "sorgum": "sorghum", "dari": "millet", "pirinc": "rice", "fasulye": "beans", "borulce": "cowpeas",
        "mercimek": "lentils", "seker": "sugar", "tuz": "salt", "yag": "oil", "un": "flour", "sut": "milk", "et": "meat", "keci eti": "meat (goat)",
        "sigir eti": "meat (beef)", "balik": "fish", "domates": "tomatoes", "sogan": "onions", "patates": "potatoes", "muz": "bananas", "yumurta": "eggs",
        "benzin": "gasoline", "mazot": "diesel", "odun": "firewood", "yer fistigi": "groundnuts", "manyok": "cassava", "makarna": "pasta"}
_EK = ("nin", "nun", "in", "un", "yi", "yu", "i", "u", "ya", "ye", "da", "de", "ta", "te", "dan", "den", "tan", "ten", "daki", "deki", "taki", "teki", "si", "su", "sinin",
       "sunun", "nde", "nda", "ndeki", "ndaki", "ki", "a", "e")
AYLAR = ["ocak", "subat", "mart", "nisan", "mayis", "haziran", "temmuz", "agustos", "eylul", "ekim", "kasim", "aralik"]
_TANIDIK = {*AYLAR, "afrika", "wpdx", "fao", "grid", "wfp", "fews", "net", "ipc", "spei", "allah", "turkce", "ingilizce", "dunya"}


def _uyar(kelime: str, ad: str) -> bool:
    return kelime == ad or kelime.startswith(ad) and len(ad) >= 4 and kelime[len(ad):] in _EK


def _yer_adlari(vt: Vt) -> list[dict]:
    if not hasattr(vt, "_yerler"):
        parca = [f"SELECT DISTINCT {s} AS ad, '{s}' AS sutun, ulke, {i} AS sira FROM hazir.{g} WHERE {s} IS NOT NULL"
                 for i, (g, s) in enumerate([("bolge_ozet", "il"), ("bolge_ozet", "yore"), ("bolge_ozet", "ilce"), ("bolge_ozet", "ara_birim"),
                                             ("pazar_fiyati", "pazar"), ("ipc_aclik", "ust_alan"), ("ipc_aclik", "alan")])]
        vt._yerler = vt.calistir(" UNION ALL ".join(parca), "şema", 20000).satirlar
    return vt._yerler


def kapsam_bul(vt: Vt, soru: str, konular: list[str]) -> Kapsam:
    """Soruda büyük harfle başlayan sözcükleri verideki yer adlarıyla eşler. Uzun ad önce, bir sözcük bir ada gider."""
    k = Kapsam()
    sozler = [(m.group(0), "'" in m.group(0) or "’" in m.group(0)) for m in re.finditer(r"[^\W\d_]+(?:['’][^\W\d_]+)*", soru)]
    duz = [" ".join(kelimeler(s)) for s, _ in sozler]
    buyuk, bos = [s[:1].isupper() for s, _ in sozler], set(range(len(sozler)))
    ulke_adlari = {" ".join(kelimeler(a)): a for a in ulkeler().values()}

    adaylar: dict[str, list[dict]] = {}
    for r in _yer_adlari(vt):
        adaylar.setdefault(" ".join(kelimeler(r["ad"])), []).append(r)
    for i in sorted(bos):
        for sade, ad in ulke_adlari.items():
            if buyuk[i] and _uyar(duz[i], sade):
                k.ulkeler.append(ad)
                bos.discard(i)
    oncelik = {"pazar": -1} if konular == ["fiyat"] else {"ust_alan": -2, "alan": -2} if "ipc" in duz else {}
    for sade in sorted(adaylar, key=lambda a: (-len(a.split()), -len(a))):
        p = sade.split()
        if len(sade) < 3:
            continue
        for i in range(len(duz) - len(p) + 1):
            yer = list(range(i, i + len(p)))
            if not all(j in bos and buyuk[j] for j in yer) or duz[i:i + len(p) - 1] != p[:-1] or not _uyar(duz[i + len(p) - 1], p[-1]):
                continue
            if i == 0 and len(p) == 1 and not sozler[0][1] and duz[0] != sade and len(sade) < 5:
                continue                                         # cümlenin ilk sözcüğü her zaman büyük başlar
            satirlar = [r for r in adaylar[sade] if not k.ulkeler or r["ulke"] in k.ulkeler]
            if not satirlar:                                     # yer var ama sorulan ülkede değil
                k.bilinmeyen.append(adaylar[sade][0]["ad"])
                bos -= set(yer)
                continue
            en = min(oncelik.get(r["sutun"], r["sira"]) for r in satirlar)
            secilen = [r for r in satirlar if oncelik.get(r["sutun"], r["sira"]) == en]
            k.yerler.append(Yer(secilen[0]["ad"], secilen[0]["sutun"], sorted({r["ulke"] for r in secilen})))
            bos -= set(yer)
    for i in sorted(bos):
        govde = re.split("['’]", sozler[i][0])[0]
        if sozler[i][1] and buyuk[i] and not govde.isupper() and not any(_uyar(duz[i], t) for t in _TANIDIK):
            k.bilinmeyen.append(govde)
    k.ulkeler = list(dict.fromkeys([*k.ulkeler, *(u for y in k.yerler for u in y.ulkeler)]))
    if "fiyat" in konular:
        k.urunler, k.urun_yok = _urunler(vt, k, duz)
    return k


def _urunler(vt: Vt, k: Kapsam, duz: list[str]) -> tuple[list[str], bool]:
    metin = [w for d in duz for w in d.split()]
    aranan = []
    for tr in sorted(URUN, key=len, reverse=True):
        p = tr.split()
        for i in range(len(metin) - len(p) + 1):
            if metin[i:i + len(p) - 1] == p[:-1] and (metin[i + len(p) - 1] == p[-1] or metin[i + len(p) - 1][:len(p[-1])] == p[-1] and metin[i + len(p) - 1][len(p[-1]):] in _EK + ("unun", "inin")):
                aranan.append(URUN[tr])
                metin[i:i + len(p)] = [""] * len(p)
    if not aranan:
        return [], False
    kosul = " OR ".join(f"urun ILIKE {yazi('%' + a + '%')}" for a in aranan if a != "flour" or len(aranan) == 1)
    pazar = [y.kosul() for y in k.yerler if y.sutun in ("pazar", "il")]
    yer = f" AND ({' OR '.join(pazar)})" if pazar else ulke_kosulu(k, " AND ")
    s = vt.calistir(f"SELECT urun, count(*) AS satir FROM hazir.pazar_fiyati WHERE ({kosul}){yer} GROUP BY urun ORDER BY satir DESC LIMIT 12", "şema")
    un = [r["urun"] for r in s.satirlar if ("flour" in aranan) == ("flour" in r["urun"].lower())]      # mısır ile mısır unu ayrı ürün
    bas = [u for u in un if any(a in u.lower().split("(")[0] for a in aranan)]                            # Milk ile Butter (cow milk) ayrı ürün
    un = bas if bas and not any("(" in a for a in aranan) else un
    return un, not un


def ulke_kosulu(k: Kapsam, once: str = "") -> str:
    return f"{once}ulke IN ({', '.join(yazi(u) for u in k.ulkeler)})" if k.ulkeler else ""


# ---- cevabın kaynağı ----
def kaynaklari_bul(vt: Vt, s: Sonuc, k: Kapsam) -> list[Kaynak]:
    """Sorgunun okuduğu görünüm ve sütunlardan hangi kurumların verisi olduğunu kod çıkarır, tarihi kaynak_durumu'ndan alır."""
    t, istenen = s.temiz, set()
    yazilan = {}
    for sutun, d in t.esitlikler():
        yazilan.setdefault(sutun, set()).add(d.name)
    yildiz = t.yildiz
    for g in t.gorunumler:
        if g == "ipc_aclik":
            istenen.add(("açlık", "IPC"))
        elif g in ("kuraklik_aylik", "ilce_kuraklik"):
            istenen.add(("kuraklık", None))
        elif g == "su_kaydi":
            istenen.add(("su", None))
        elif g == "pazar_fiyati":
            istenen.add(("fiyat", None))
        elif g == "su_fiyati":
            istenen.add(("su fiyatı", None))
        elif g == "bolge_ozet":
            konular = {sutun_konusu(c) for c in t.sutunlar} - {None}
            for konu in konular or (set(KONULAR) if yildiz else {"açlık"}):
                istenen.add((konu, "FEWS NET" if konu == "açlık" else None))
        else:                                                    # veri_durumu, kaynak_durumu, aktarma: konu sütunuyla süzülür
            for konu in yazilan.get("konu") or {*KONULAR, "su fiyatı"}:
                istenen.add((konu, "FEWS NET" if konu == "açlık" and g != "kaynak_durumu" else None))
    adlar = yazilan.get("kaynak", set()) | yazilan.get("fiyat_kaynagi", set()) | {r[c] for r in s.satirlar for c in ("kaynak", "fiyat_kaynagi") if isinstance(r.get(c), str)}
    ulke = yazilan.get("ulke", set()) or set(k.ulkeler)
    kosul = f" AND ulke IN ({', '.join(yazi(u) for u in sorted(ulke))})" if ulke else ""
    durum = vt.calistir(f"SELECT konu, kaynak, max(en_yeni_tarih) AS tarih FROM hazir.kaynak_durumu WHERE kayit_sayisi IS NOT NULL{kosul} "
                        "GROUP BY konu, kaynak ORDER BY konu, kaynak", "kaynak").satirlar
    if not durum and kosul:
        return []
    kayitli = {r["konu"] for r in durum}
    if any(a not in kayitli for a, _ in istenen):                # o konuda hiç kayıt yok: bakılan ama kaydı olmayan kaynak yazılır, tarihi boş kalır
        bos = vt.calistir(f"SELECT DISTINCT konu, kaynak FROM hazir.kaynak_durumu WHERE kayit_sayisi IS NULL{kosul} ORDER BY konu, kaynak", "kaynak").satirlar
        durum += [{**r, "tarih": None} for r in bos if r["konu"] not in kayitli]
    bulunan = {r["kaynak"]: r["tarih"] for r in durum if any(r["konu"] == a and b in (None, r["kaynak"]) for a, b in istenen)}
    if adlar & set(bulunan):
        bulunan = {a: t for a, t in bulunan.items() if a in adlar}
    return [Kaynak(ad=a, tarih=t) for a, t in bulunan.items()]
