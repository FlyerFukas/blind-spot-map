"""Kaynak yolları, ölçü günü ve tazelik sınırları. Dosyaların yeri değişince yalnız burası değişir."""
import datetime as dt, tomllib
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
ACIK, FEWS, IPC, BEKLEYEN = (KOK / "veri" / k / "ham" for k in ("acik", "fews", "ipc", "izin_bekleyen"))   # kod/indir/indir.py buraya indirir
SITE = KOK / "harita"          # sayfanın kalıbı, metni ve kodu
YAYIN = KOK / "yayin"          # üretilen siteler: yayin/tam ve yayin/izinli, depoya girmez
AYAR = KOK / "ayar/yayin.toml"
CEVRE = Path(__file__).parent / "cevre_ulkeler.json"   # Natural Earth 1:50m (world-atlas 2.0.2), kamu malı
CEVRE_IZIN = CEVRE.with_name("WORLD-ATLAS-LISANS.txt")   # world-atlas'ın ISC metni, veri/cevre.json ile birlikte siteye girer

OLCU_GUNU = "2026-12-30"
TAZE_YIL, ESKI_YIL = 3, 5          # 3 yıla kadar taze, 3-5 yıl eski, sonrası çok eski
# Bir tazelik sınırının başladığı iki gün: taze ve eski. "Çok eski" sınırı tazeden hep aynı uzaklıkta durur (3 yılda 5, 1 yılda 3).
def sinir(yil):
    g = dt.date.fromisoformat(OLCU_GUNU); geri = lambda n: (g.replace(year=g.year - n) if (g.month, g.day) != (2, 29) else dt.date(g.year - n, 2, 28)).isoformat()
    return [geri(yil), geri(yil + ESKI_YIL - TAZE_YIL)]
def gun_sayi(t): return int(t.strftime("%Y%m%d")) if t else 0          # 30.12.2023 -> 20231230, tarih yoksa 0
def sinir_sayi(yil): return [int(x.replace("-", "")) for x in sinir(yil)]

CSV, GEOJSON, CSV_BEKLEYEN, BENIOKU = "blind-spot-regions.csv", "blind-spot-regions.geojson", "other-water-sources-permission-pending.csv", "README.txt"   # indirilen dosyalar

KRIZ = 3                           # açlık düzeyi 3 ve üstü

ULKELER = {"KEN": "Kenya", "ETH": "Etiyopya", "SOM": "Somali", "UGA": "Uganda", "NGA": "Nijerya"}

NUFUS = tomllib.loads((KOK / "ayar/kaynaklar.toml").read_text(encoding="utf-8"))["kaynak"]["ghs_pop"]; NUFUS_YIL = NUFUS["yil"]   # nüfus tahmininin yılı

def aclik(u): return FEWS / f"fews_aclik_{u}.geojson"

# Yayın izni olmayan kaynakların dosyaları, sayıları, kuralları ve metni ayrı dosyada durur. Açık depoda bu dosya yoktur, o zaman yalnız izinli sürüm üretilir.
BEKLEYEN_AYAR = KOK / "ayar/bekleyen.toml"
B = tomllib.loads(BEKLEYEN_AYAR.read_text(encoding="utf-8")) if BEKLEYEN_AYAR.exists() else {}
TOPLU_GUN, TOPLU_EN_AZ = (B.get("toplu", {}).get(a) for a in ("toplu_gun", "toplu_en_az"))
KURUMSUZ, IZLEME = (tuple(B.get("su_turu", {}).get(a, ())) for a in ("kurumsuz", "izleme"))   # kurum adı yazmayan kaynak; aynı kuyuya yeniden yeniden bakan kaynak

KURAK_HARIC = ("NGA",)   # Nijerya'nın SPEI değerleri 2020'den beri hep eksi, bağımsız yağış verisi (CHIRPS) 2026 için bunu desteklemiyor: değer yayımlanmaz
KURAK = dict(agir=-1.5, orta=-1.0)   # SPEI-12 eşikleri (Dünya Meteoroloji Örgütü'nün SPI sınıfları): -1,5 ve altı ağır ya da aşırı kurak, -1 ve altı orta

SU = {  # kaynak: ülke -> dosya
    "wpdx": {u: ACIK / f"wpdx/wpdx_{u}.csv" for u in ULKELER if u != "SOM"},   # Somali'nin WPdx kaydı yok
} | {k: {u: BEKLEYEN / y for u, y in d.items()} for k, d in B.get("su_dosya", {}).items()}

# 30.12.2026 verisiyle beklenen sayılar. Tutmazsa üretim durur, siteye yazılmaz. Veri yenilenince farkın nedeni bulunur, sonra burası değişir.
BEKLENEN = dict(bolge=2589, kriz=772, wpdx=dict(taze=0, eski=24, cok_eski=260, yok=488), yardim_dahil=30, uclu=dict(agir=388, agir_kayitsiz=236)) | B.get("beklenen", {})
