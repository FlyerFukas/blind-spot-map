"""Ajanların tek dosya kapısı. Başka hiçbir modül dosya açmaz, test/test_kapi.py buna bakar.

Kilitler burada durur, ayar dosyasından açılamaz:
  1. sinav/ okunamaz, listelenemez, var mı diye sorulamaz.
  2. Okuma yalnız OKUNUR listesinden, yazma yalnız ajanlar/kayit ve ajanlar/toplu içine.
     İki dar istisna: ajan_parolasi (yalnız salt okunur kullanıcının parolası) ve soru_dosyasi (yalnız numara, soru metni ve istenen alanlar).
  3. cikti/ içine yalnız insanın "evet" dediği cevap, harfi harfine aynıysa yazılır.
kilitle() bunları bütün sürece yayar: kapıyı atlayıp open() ya da komut çalıştırmak da reddedilir.
"""
import hashlib
import json
import os
import re
import sys
import threading
from datetime import datetime
from pathlib import Path

from .arama import kelimeler
from .bicim import Alan

KOK = Path(__file__).resolve().parents[2]
SINAV = KOK / "sinav"
KAYIT = KOK / "ajanlar" / "kayit"
CIKTI = KOK / "ajanlar" / "cikti"
TOPLU = KOK / "ajanlar" / "toplu"
OKUNUR = ("ajanlar", "ayar", "belgeler", "harita/veri")
PAROLA_DOSYASI = "kod/veritabani/.env"
ONAY_DEFTERI = "onay.jsonl"
YAYIN_DOSYASI = "onayli_cevaplar.jsonl"


class KapiReddi(PermissionError):
    """İzin verilmeyen dosya ya da işlem."""


class SinavKilidi(KapiReddi):
    """sinav/ klasörüne uzanma denemesi."""


def _icinde(yol, klasor) -> bool:
    y, k = os.path.normcase(str(yol)), os.path.normcase(str(klasor))
    return y == k or y.startswith(k.rstrip("\\/") + os.sep)


def _sinavda(yol: Path) -> bool:
    if _icinde(yol, SINAV):
        return True
    for ust in (yol, *yol.parents):          # ad başka görünse de aynı klasör mü
        try:
            if os.path.samefile(ust, SINAV):
                return True
        except OSError:
            continue
    return False


def coz(yol) -> Path:
    """Yolu gerçek yerine çevirir (.., ters bölü, harf, bağlantı) ve izni denetler."""
    metin = os.fspath(yol)
    if not isinstance(metin, str) or not metin.strip() or "\0" in metin:
        raise KapiReddi("Geçersiz yol")
    metin = metin.replace("\\", "/")
    surucusuz = re.sub(r"^[A-Za-z]:/", "/", metin)
    if metin.startswith("//") or ":" in surucusuz:                      # ağ yolu, aygıt yolu, C:sinav, dosya::$DATA
        raise KapiReddi(f"Bu yol biçimi kabul edilmez: {yol}")
    if any(p not in (".", "..") and p != p.rstrip(". ") for p in metin.split("/")):   # Windows sondaki nokta ve boşluğu atar
        raise KapiReddi(f"Bu yol biçimi kabul edilmez: {yol}")
    ham = Path(os.path.normpath(KOK / metin))
    gercek = Path(os.path.realpath(KOK / metin))
    if _sinavda(ham) or _sinavda(gercek):
        raise SinavKilidi("sinav/ ajanlara kapalı")
    if gercek.name.lower().startswith(".env") or not any(_icinde(gercek, KOK / k) for k in OKUNUR):
        raise KapiReddi(f"Okunabilir klasörlerin dışında: {yol}")
    if gercek.is_file() and gercek.stat().st_nlink > 1:                 # sabit bağlantı aslını gizler
        raise KapiReddi(f"Birden çok adı olan dosya açılmaz: {yol}")
    return gercek


def oku(yol) -> str:
    return oku_bayt(yol).decode("utf-8-sig")


def oku_bayt(yol) -> bytes:
    """PDF gibi dosyalar için. Kitaplığa yol değil, bu baytlar (io.BytesIO) verilir."""
    return coz(yol).read_bytes()


def var_mi(yol) -> bool:
    return coz(yol).exists()


def listele(klasor, desen="*") -> list[str]:
    """Klasördeki dosyalar, proje köküne göre. İzinsiz olanlar listede görünmez."""
    bulunan = []
    for p in sorted(coz(klasor).glob(desen)):
        try:
            if coz(p).is_file():
                bulunan.append(p.relative_to(KOK).as_posix())
        except KapiReddi:
            continue
    return bulunan


def ajan_parolasi() -> str:
    """Salt okunur kullanıcının parolası. Yöneticininki hiçbir zaman dönmez. Yalnız ekip/vt.py çağırır."""
    for satir in (KOK / PAROLA_DOSYASI).read_text(encoding="utf-8").splitlines():
        ad, _, deger = satir.partition("=")
        if ad.strip() == "KORNOKTA_AJAN_PAROLA":
            return deger.strip()
    raise KapiReddi("Ajan parolası bulunamadı")


def _alanlar(liste, sira: int) -> list[dict]:
    """İstenen alanlar: ad ya da {"ad", "aciklama", "tip"}. Başka anahtar atılır."""
    if liste is None:
        return []
    if not isinstance(liste, list):
        raise ValueError(f"{sira}. sorunun alanlar bölümü liste değil")
    try:
        alanlar = [Alan(ad=a.strip()) if isinstance(a, str) else Alan(**{k: v.strip() for k, v in a.items() if k in ("ad", "aciklama", "tip") and v is not None}) for a in liste]
    except (AttributeError, TypeError, ValueError):
        raise ValueError(f"{sira}. sorunun alanlarından birinin adı yok ya da biçimi bozuk") from None
    adlar = [" ".join(kelimeler(a.ad)) for a in alanlar]
    if "" in adlar or len(set(adlar)) != len(adlar):
        raise ValueError(f"{sira}. soruda aynı alan iki kez var ya da alan adında harf yok")
    return [a.model_dump() for a in alanlar]


def soru_dosyasi(yol) -> list[tuple[str, str, list[dict]]]:
    """Toplu çıkışın soruları: [{"id": ..., "soru": ..., "alanlar": [...]}] ya da {"sorular": [...]}. Dosyadaki başka alanlar burada atılır.

    Dosya projenin dışında da durabilir, sinav/ içinde duramaz.
    """
    metin = os.fspath(yol).replace("\\", "/")
    if metin.startswith("//") or ":" in re.sub(r"^[A-Za-z]:/", "/", metin) or any(p not in (".", "..") and p != p.rstrip(". ") for p in metin.split("/")):
        raise KapiReddi(f"Bu yol biçimi kabul edilmez: {yol}")
    ham, gercek = Path(os.path.abspath(metin)), Path(os.path.realpath(metin))
    if _sinavda(ham) or _sinavda(gercek):
        raise SinavKilidi("sinav/ ajanlara kapalı, soru dosyasını başka bir yere koy")
    if gercek.suffix.lower() != ".json" or not gercek.is_file():
        raise KapiReddi(f"Soru dosyası bulunamadı ya da .json değil: {yol}")
    if gercek.stat().st_nlink > 1:
        raise KapiReddi(f"Birden çok adı olan dosya açılmaz: {yol}")
    veri = json.loads(gercek.read_text(encoding="utf-8-sig"))
    liste = veri.get("sorular") if isinstance(veri, dict) else veri
    if not isinstance(liste, list) or not liste:
        raise ValueError("Soru dosyası boş ya da liste değil")
    sorular = []
    for i, s in enumerate(liste, 1):
        no, soru = (s.get("id"), s.get("soru")) if isinstance(s, dict) else (None, None)
        if not isinstance(no, (str, int)) or isinstance(no, bool) or not str(no).strip() or not isinstance(soru, str) or not soru.strip():
            raise ValueError(f"{i}. sorunun id ya da soru alanı yok")
        sorular.append((str(no), soru.strip(), _alanlar(s.get("alanlar"), i)))
    if len({no for no, *_ in sorular}) != len(sorular):
        raise ValueError("Aynı id iki soruda var")
    return sorular


# ---- yazma ----
_izin = threading.local()
_sira = threading.Lock()          # denetçi dört konuya aynı anda bakar, satırlar birbirine karışmasın


def _satir_ekle(dosya: Path, kayit: dict):
    with _sira:
        _izin.acik = True
        try:
            dosya.parent.mkdir(parents=True, exist_ok=True)
            with open(dosya, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(kayit, ensure_ascii=False, default=str) + "\n")
        finally:
            _izin.acik = False


def kaydet(ad: str, kayit: dict):
    """ajanlar/kayit/<ad>.jsonl dosyasına bir satır ekler."""
    if not re.fullmatch(r"[a-z_]+", ad) or f"{ad}.jsonl" == ONAY_DEFTERI:
        raise KapiReddi(f"Bu kayıt dosyasına yazılamaz: {ad}")
    _satir_ekle(KAYIT / f"{ad}.jsonl", kayit)


def ozet(cevap: dict) -> str:
    return hashlib.sha256(json.dumps(cevap, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _kararlar(kosu: str) -> list[dict]:
    defter = KAYIT / ONAY_DEFTERI
    if not defter.exists():
        return []
    return [k for k in map(json.loads, defter.read_text(encoding="utf-8").splitlines()) if k["kosu"] == kosu]


def karar_yaz(kosu: str, karar: str, cevap: dict):
    """İnsanın kararı. Bir koşunun kararı bir kez yazılır, sonradan değişmez. Yalnız ekip/onay.py çağırır."""
    if _kararlar(kosu):
        raise KapiReddi("Bu koşunun kararı zaten verilmiş")
    _satir_ekle(KAYIT / ONAY_DEFTERI, {"zaman": datetime.now().isoformat(timespec="seconds"), "kosu": kosu,
                                       "karar": "evet" if karar == "evet" else "hayır", "ozet": ozet(cevap)})


def yayinla(kosu: str, cevap: dict):
    """Onaylı cevabı çıktıya koyar. Durumdaki "onay" alanına değil, deftere bakar."""
    kararlar = _kararlar(kosu)
    if len(kararlar) != 1 or kararlar[0]["karar"] != "evet":
        raise KapiReddi("İnsan onayı yok, cevap çıktıya konmadı")
    if kararlar[0]["ozet"] != ozet(cevap):
        raise KapiReddi("Cevap onaylanan metinden farklı, çıktıya konmadı")
    _satir_ekle(CIKTI / YAYIN_DOSYASI, cevap)


def _toplu_yolu(ad: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}(\.durum)?", ad):
        raise KapiReddi(f"Dosya adı yalnız harf, rakam, tire ve alt çizgi olabilir: {ad}")
    return TOPLU / f"{ad}.json"


def toplu_oku(ad: str):
    yol = _toplu_yolu(ad)
    return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else None


def toplu_yaz(ad: str, veri) -> Path:
    """Onaylanmamış toplu cevaplar. Yalnız ajanlar/toplu içine yazar, cikti/ ile ve onay defteriyle ilgisi yoktur.

    Önce yanına yazıp sonra yerine koyar: yarıda kesilirse eski dosya sağlam kalır.
    """
    yol = _toplu_yolu(ad)
    with _sira:
        _izin.acik = True
        try:
            yol.parent.mkdir(parents=True, exist_ok=True)
            gecici = yol.with_suffix(".yeni")
            with open(gecici, "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(veri, ensure_ascii=False, indent=1))
            os.replace(gecici, yol)
        finally:
            _izin.acik = False
    return yol


# ---- süreç kilidi ----
_YAZAN = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_kilitli = False


def _bekci(olay, arg):
    if olay in ("subprocess.Popen", "os.system", "os.startfile", "os.exec", "os.spawn", "_winapi.CreateProcess"):
        raise KapiReddi("Ajan sürecinden komut çalıştırılamaz")
    if olay == "open":
        yol, kip, bayrak = arg
        yazma = bool(set(kip) & set("wax+")) if isinstance(kip, str) else bool((bayrak or 0) & _YAZAN)
    elif olay in ("os.listdir", "os.scandir", "sqlite3.connect"):
        yol, yazma = arg[0], False
    elif olay in ("os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.truncate"):
        yol, yazma = arg[0], True
    elif olay in ("os.link", "os.symlink", "_winapi.CreateJunction"):
        raise KapiReddi("Ajan sürecinde bağlantı kurulamaz")
    else:
        return
    if yol is None:
        yol = "."
    if isinstance(yol, bytes):
        yol = os.fsdecode(yol)
    if not isinstance(yol, (str, os.PathLike)):
        return                                                          # açık dosya numarası
    metin = os.fspath(yol)
    if metin.lower() in ("nul", "\\\\.\\nul", ":memory:"):
        return
    gercek = os.path.realpath(metin)
    if gercek.startswith("\\\\"):
        raise KapiReddi(f"Ağ ya da aygıt yolu açılmaz: {metin}")
    if _icinde(gercek, SINAV):
        raise SinavKilidi("sinav/ ajanlara kapalı")
    if yazma and _icinde(gercek, KOK) and not getattr(_izin, "acik", False):
        raise KapiReddi(f"Proje içine yalnız kapıdan yazılır: {metin}")


def kilitle():
    """Bu süreçte geri alınamaz. sor.py ilk iş olarak çağırır."""
    global _kilitli
    if not _kilitli:
        sys.addaudithook(_bekci)
        _kilitli = True
