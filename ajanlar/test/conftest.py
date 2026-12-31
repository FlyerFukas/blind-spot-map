import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

# pytest'in ortak geçici klasörü bazı bilgisayarlarda başka bir hesaba ait kalıyor, kendi klasörümüzü kullanıyoruz
_gecici = Path(tempfile.gettempdir()) / "kornokta-ajan-test"
_gecici.mkdir(exist_ok=True)
os.environ.setdefault("PYTEST_DEBUG_TEMPROOT", str(_gecici))

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ekip import kapi  # noqa: E402
from ekip.model import Model  # noqa: E402
from ekip.sqlkapi import denetle  # noqa: E402
from ekip.vt import Sonuc, Vt  # noqa: E402


class SahteModel(Model):
    """Gerçek model yerine: iş adına göre sırayla hazır yanıt verir. Son yanıt tekrarlanır."""

    def __init__(self, olcum, yanitlar):
        super().__init__(olcum)
        self.yanitlar = {k: list(v) for k, v in yanitlar.items()}
        self.girdiler = []

    def _cagir(self, mesajlar, sema, sure):
        is_adi = {"neden": "yonlendirici", "cevap": "yazar", "itiraz": "elestirmen", "istenen": "denetci", "plan": "sql_yazar"}[next(iter(sema["properties"]))]
        self.girdiler.append((is_adi, mesajlar[-1]["content"]))
        s = self.yanitlar[is_adi] if is_adi in self.yanitlar or is_adi != "denetci" else [{"istenen": "deneme", "tur": "kayitta_yazan"}]
        y = s.pop(0) if len(s) > 1 else s[0]
        if is_adi == "yazar" and isinstance(y, dict):
            y = {"yanlis_varsayim": "", **y}
        return (y if isinstance(y, str) else json.dumps(y)), 100, 10


class SahteVt(Vt):
    """Gerçek veritabanı yerine. Kapıdan gerçekten geçer, yalnız _cek sahtedir.

    ozel: görünüm adı ya da SQL parçası -> satırlar (ya da satır dönen işlev). Eşleşmeyen sorgu tek boş satır döner.
    """

    def __init__(self, ozel=None):
        super().__init__("sahte", "k")
        self.ozel, self.sorulan, self.kapandi = ozel or {}, [], False

    def _cek(self, sql, en_cok, sure):
        self.sorulan.append(sql)
        for parca, satirlar in {**self.ozel, **self.TEMEL}.items():
            if parca in sql:
                satirlar = satirlar(sql) if callable(satirlar) else satirlar
                return [dict(r) for r in satirlar[:en_cok]], len(satirlar) > en_cok
        adlar = [i.alias_or_name for i in denetle(sql).agac.selects] if "AS sorgu LIMIT" not in sql else [
            i.alias_or_name for i in denetle(sql[len("SELECT * FROM ("):sql.rindex(") AS sorgu")]).agac.selects]
        return [{a: 0 if a[:1] in "nt" and a[1:].isdigit() or a == "t" else None for a in adlar}], False

    def kapat(self):
        self.kapandi = True

    TEMEL = {
        "FROM hazir.sozluk": [{"gorunum": g, "sutun": s, "tur": t, "aciklama": "a"} for g, s, t in [
            ("bolge_ozet", None, None), ("bolge_ozet", "ulke", "text"), ("bolge_ozet", "il", "text"), ("bolge_ozet", "bolge_adi", "text"),
            ("bolge_ozet", "su_yasi", "text"), ("bolge_ozet", "krizde", "boolean"), ("su_kaydi", None, None), ("su_kaydi", "ulke", "text"),
            ("su_kaydi", "il", "text"), ("su_kaydi", "kaynak", "text"), ("su_kaydi", "kayit_sayisi", "integer"), ("kaynak_durumu", None, None), ("pazar_fiyati", "il", "text"), ("pazar_fiyati", "pazar", "text")]],
        "MAX(olcu_gunu)": [{"olcu_gunu": "2026-12-30"}],
        "AS sutun, ulke": [{"ad": "Turkana", "sutun": "il", "ulke": "Kenya", "sira": 0}, {"ad": "Lower Juba", "sutun": "il", "ulke": "Somali", "sira": 0},
                           {"ad": "Lodwar", "sutun": "pazar", "ulke": "Kenya", "sira": 4}],
        "MAX(en_yeni_tarih) AS tarih": [{"konu": "su", "kaynak": "WPdx", "tarih": "2024-12-01"}, {"konu": "açlık", "kaynak": "FEWS NET", "tarih": "2026-10-01"}],
        'SELECT DISTINCT "ulke"': [{"d": "Kenya"}, {"d": "Somali"}],
        'SELECT DISTINCT "il"': [{"d": "Turkana"}, {"d": "Lower Juba"}],
        'SELECT DISTINCT "su_yasi"': [{"d": "yok"}, {"d": "5+ yıl"}, {"d": "0-3 yıl"}],
        'SELECT DISTINCT "kaynak"': [{"d": "WPdx"}, {"d": "GRID3"}],
    }


def yol(ad, konular=("su",), ulkeler=("KEN",)):
    return {"neden": "deneme", "yol": ad, "konular": list(konular), "ulkeler": list(ulkeler)}


@pytest.fixture(autouse=True)
def klasor(tmp_path, monkeypatch):
    """Kayıt ve çıktı gerçek klasöre değil geçici yere gider."""
    monkeypatch.setattr(kapi, "KAYIT", tmp_path / "kayit")
    monkeypatch.setattr(kapi, "CIKTI", tmp_path / "cikti")
    monkeypatch.setattr(kapi, "TOPLU", tmp_path / "toplu")
    return tmp_path


def satirlar(dosya):
    return [json.loads(s) for s in dosya.read_text(encoding="utf-8").splitlines()] if dosya.exists() else []
