"""Her sorunun sınırı ve kaydı: token, süre, araç çağrısı, kaçı dolu döndü. Kayıt: ajanlar/kayit/olcum.jsonl"""
import time
from contextlib import contextmanager
from datetime import datetime

from . import kapi


class SinirAsildi(RuntimeError):
    """Süre ya da araç sınırı doldu. Yarım cevap verilmez, soru durur."""


class Olcum:
    def __init__(self, kosu: str, soru: str, sinir: dict):
        self.kosu, self.soru, self.sinir = kosu, soru, sinir
        self.model_cagrilari: list[dict] = []
        self.arac_cagrilari: list[dict] = []
        self._biriken, self._basla = 0.0, None

    # ---- süre: yalnız ekip çalışırken sayılır, insan beklenirken durur ----
    @contextmanager
    def calisiyor(self):
        self._basla = time.monotonic()
        try:
            yield
        finally:
            self._biriken, self._basla = self.gecen(), None

    def gecen(self) -> float:
        return self._biriken + (time.monotonic() - self._basla if self._basla is not None else 0)

    def kalan(self) -> float:
        kalan = self.sinir["sure_sn"] - self.gecen()
        if kalan <= 0:
            raise SinirAsildi(f"Süre sınırı doldu ({self.sinir['sure_sn']} sn)")
        return kalan

    # ---- çağrılar ----
    def model(self, is_adi: str, giris: int, cikis: int, sn: float):
        self.model_cagrilari.append({"is": is_adi, "giris": giris, "cikis": cikis, "sn": round(sn, 1)})

    def arac(self, ad: str, islev, *girdi):
        """Bütün araçlar (SQL dahil) buradan çağrılır. Girdi kaydedilir, dönen satır sınırda kesilir."""
        self.kalan()
        if len(self.arac_cagrilari) >= self.sinir["arac"]:
            raise SinirAsildi(f"Araç çağrısı sınırı doldu ({self.sinir['arac']})")
        kayit = {"arac": ad, "girdi": [str(g) for g in girdi], "dolu": False, "satir": 0, "kesildi": False, "hata": None}
        self.arac_cagrilari.append(kayit)
        t = time.monotonic()
        try:
            sonuc = islev(*girdi)
        except Exception as h:
            kayit["hata"] = f"{type(h).__name__}: {h}"
            raise
        finally:
            kayit["sn"] = round(time.monotonic() - t, 2)
        satirlar = sonuc if isinstance(sonuc, list) else getattr(sonuc, "satirlar", None)
        if satirlar is not None:
            kayit["satir"], kayit["dolu"] = len(satirlar), bool(satirlar)
            kayit["kesildi"] = bool(getattr(sonuc, "kesildi", False))      # SQL fazlasını veritabanından hiç almaz, kendisi söyler
            if len(satirlar) > self.sinir["satir"]:
                kayit["kesildi"] = True
                del satirlar[self.sinir["satir"]:]
        else:
            kayit["dolu"] = bool(sonuc)
        self.kalan()
        return sonuc

    def ozet(self) -> dict:
        m, a = self.model_cagrilari, self.arac_cagrilari
        return {"sure_sn": round(self.gecen(), 1), "token_giris": sum(x["giris"] for x in m), "token_cikis": sum(x["cikis"] for x in m),
                "model_cagri": len(m), "arac_cagri": len(a), "arac_dolu": sum(x["dolu"] for x in a)}

    def kaydet(self, **ek):
        kapi.kaydet("olcum", {"zaman": datetime.now().isoformat(timespec="seconds"), "kosu": self.kosu, "soru": self.soru,
                              **self.ozet(), **ek, "modeller": self.model_cagrilari, "araclar": self.arac_cagrilari})
