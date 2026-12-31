"""Toplu çıkış: biçim, yayına geçememe, kaldığı yerden sürme, soru dosyasının sınırları."""
import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import SahteModel, SahteVt, satirlar, yol

from ekip import akis, kapi
from ekip.bicim import Cevap

AJANLAR = Path(__file__).resolve().parents[1]
CEVAP = {"id", "cevap", "karar", "alanlar", "soylenemez_nedeni", "yanlis_varsayim", "uyarilar", "sorgular", "sayilar", "kaynaklar"}


def toplu():
    """toplu.py içe alınırken süreci kilitler. Testte kilit istemiyoruz, kilitli hali aşağıda ayrı süreçte denenir."""
    asil, kapi.kilitle = kapi.kilitle, lambda: None
    try:
        import toplu as t
    finally:
        kapi.kilitle = asil
    return t


def dosya(klasor, sorular):
    y = klasor / "sorular.json"
    y.write_text(json.dumps(sorular, ensure_ascii=False), encoding="utf-8")
    return y


class Sorucu:
    """Gerçek akış, sahte model ve veritabanı. patlayan içindeki numaralarda hata verir."""

    def __init__(self, patlayan=()):
        self.patlayan, self.sorulan, self.modeller = set(patlayan), [], []

    def __call__(self, soru, onay_iste, no, vt_adi, alanlar=()):
        self.sorulan.append((no, soru, onay_iste, vt_adi))
        if no in self.patlayan:
            raise RuntimeError("bozuldu")

        def kur(olcum):
            self.modeller.append(SahteModel(olcum, {"yonlendirici": [yol("veri")], "sql_yazar": [{"plan": "", "sql": "SELECT count(*) AS adet FROM bolge_ozet"}],
                                                    "yazar": [{"cevap": "7 bölge var."}], "elestirmen": [{"itiraz": "", "yeterli": True}]}))
            return self.modeller[-1]
        return akis.soru_sor(soru, onay_iste, no, model=kur, vt=SahteVt({"AS adet": [{"adet": 7}]}), alanlar=list(alanlar))


SORULAR = [{"id": "1", "soru": "Kaç bölge var?"}, {"id": "2", "soru": "Turkana'da kaç bölge var?"}, {"id": 3, "soru": "Kenya'da kaç bölge var?"}]


def test_bicim_ve_yayin_yok(klasor):
    s = Sorucu()
    r = toplu().toplu_sor(dosya(klasor, SORULAR), sorucu=s, yaz=lambda m: None)
    cevaplar = json.loads((klasor / "toplu/cevaplar.json").read_text(encoding="utf-8"))
    assert r == {"cevap": 3, "atlanan": 0, "hatali": []} and [c["id"] for c in cevaplar] == ["1", "2", "3"]
    for c in cevaplar:
        assert set(c) == CEVAP and Cevap(**c) and c["karar"] == "cevaplandı" and c["alanlar"] == {"adet": 7}
        assert all(set(u) == {"sorun", "konu", "yer", "aciklama"} for u in c["uyarilar"]) and all(set(k) == {"ad", "tarih"} for k in c["kaynaklar"])
    assert not (klasor / "cikti").exists() and not (klasor / "kayit/onay.jsonl").exists()       # ne yayın ne onay kaydı
    assert all(o is None for _, _, o, _ in s.sorulan)
    kayit = satirlar(klasor / "kayit/olcum.jsonl")
    assert all(k["onay"] == "sorulmadı" and not k["yayinlandi"] and k["denetlendi"] for k in kayit)
    for k, c in zip(kayit, cevaplar):                                                            # sonradan da yayımlanamaz
        with pytest.raises(kapi.KapiReddi):
            kapi.yayinla(k["kosu"], c)


def test_toplu_akista_onay_ve_yayin_dugumu_yok():
    assert {"onay", "yayin"} & set(akis.akis_kur(None, None, True).get_graph().nodes) == {"onay", "yayin"}
    assert not {"onay", "yayin"} & set(akis.akis_kur(None, None, False).get_graph().nodes)
    agac = ast.parse((AJANLAR / "toplu.py").read_text(encoding="utf-8"))
    adlar = {getattr(d.func, "attr", getattr(d.func, "id", "")) for d in ast.walk(agac) if isinstance(d, ast.Call)}
    assert not adlar & {"yayinla", "karar_yaz", "open", "kaydet"}


def test_yalniz_no_ve_soru_modele_ulasir(klasor):
    s = Sorucu()
    ek = [{"id": "1", "soru": "Kaç bölge var?", "beklenen": "GIZLICEVAP", "tur": "GIZLITUR", "not": {"x": "GIZLINOT"}}]
    toplu().toplu_sor(dosya(klasor, {"aciklama": "GIZLIUST", "sorular": ek}), sorucu=s, yaz=lambda m: None)
    hepsi = json.dumps(s.modeller[0].girdiler) + str(s.sorulan) + "".join(f.read_text(encoding="utf-8") for k in ("kayit", "toplu") for f in (klasor / k).iterdir())
    assert "Kaç bölge" in hepsi and "GIZLI" not in hepsi


def test_alanlar_dosyadan_cevaba(klasor):
    s = Sorucu()
    y = dosya(klasor, [{**SORULAR[0], "alanlar": ["Adet", {"ad": "ay", "aciklama": "gözlem ayı", "beklenen": "GIZLI"}]}, SORULAR[1]])
    toplu().toplu_sor(y, sorucu=s, yaz=lambda m: None)
    a, b = kapi.toplu_oku("cevaplar")
    assert a["alanlar"] == {"Adet": 7, "ay": None} and b["alanlar"] == {"adet": 7}          # ne eksik ne fazla
    girdi = json.dumps(s.modeller[0].girdiler, ensure_ascii=False)
    assert "gözlem ayı" in girdi and "GIZLI" not in girdi
    y = dosya(klasor, [{**SORULAR[0], "alanlar": ["adet"]}, SORULAR[1]])                     # alanı değişen soru yeniden sorulur
    s = Sorucu()
    toplu().toplu_sor(y, sorucu=s, yaz=lambda m: None)
    assert [n for n, *_ in s.sorulan] == ["1"] and kapi.toplu_oku("cevaplar")[0]["alanlar"] == {"adet": 7}


def test_hata_otekileri_durdurmaz_ve_kaldigi_yerden_surer(klasor):
    y = dosya(klasor, SORULAR)
    r = toplu().toplu_sor(y, sorucu=Sorucu({"2"}), yaz=lambda m: None)
    assert r["hatali"] == ["2"] and [c["id"] for c in kapi.toplu_oku("cevaplar")] == ["1", "3"]
    assert "bozuldu" in kapi.toplu_oku("cevaplar.durum")["hatalar"]["2"]["hata"]
    s = Sorucu()
    r = toplu().toplu_sor(y, sorucu=s, yaz=lambda m: None)
    assert [n for n, *_ in s.sorulan] == ["2"] and r["atlanan"] == 2 and [c["id"] for c in kapi.toplu_oku("cevaplar")] == ["1", "2", "3"]
    assert not kapi.toplu_oku("cevaplar.durum")["hatalar"]


def test_her_cevap_bitince_yazilir(klasor):
    class Kesilen(Sorucu):
        def __call__(self, soru, onay_iste, no, vt_adi, alanlar=()):
            if no == "2":
                raise KeyboardInterrupt
            return super().__call__(soru, onay_iste, no, vt_adi, alanlar)
    with pytest.raises(KeyboardInterrupt):
        toplu().toplu_sor(dosya(klasor, SORULAR), sorucu=Kesilen(), yaz=lambda m: None)
    assert [c["id"] for c in kapi.toplu_oku("cevaplar")] == ["1"]


def test_degisen_soru_yeniden_sorulur_baska_vt_karismaz(klasor):
    toplu().toplu_sor(dosya(klasor, SORULAR), sorucu=Sorucu(), yaz=lambda m: None)
    s = Sorucu()
    y = dosya(klasor, [{**SORULAR[0], "soru": "Kaç il var?"}, *SORULAR[1:]])
    toplu().toplu_sor(y, sorucu=s, yaz=lambda m: None)
    assert [n for n, *_ in s.sorulan] == ["1"]
    with pytest.raises(ValueError, match="başka ad"):
        toplu().toplu_sor(y, "baska_vt", sorucu=s, yaz=lambda m: None)
    toplu().toplu_sor(y, "baska_vt", "ikinci", sorucu=s, yaz=lambda m: None)
    assert s.sorulan[-1][3] == "baska_vt"


@pytest.mark.parametrize("icerik", [[], {}, [{"soru": "x"}], [{"id": "1"}], [{"id": "1", "soru": " "}], ["x"], [{"id": "1", "soru": "a"}, {"id": 1, "soru": "b"}],
                                    [{"id": "1", "soru": "a", "alanlar": "x"}], [{"id": "1", "soru": "a", "alanlar": [{"aciklama": "x"}]}], [{"id": "1", "soru": "a", "alanlar": ["x", "X"]}]])
def test_bozuk_soru_dosyasi(klasor, icerik):
    with pytest.raises(ValueError):
        kapi.soru_dosyasi(dosya(klasor, icerik))


def test_sinav_icinden_soru_dosyasi_verilemez(tmp_path, monkeypatch):
    kok = tmp_path / "proje"
    (kok / "sinav").mkdir(parents=True)
    (kok / "belgeler").mkdir()
    (kok / "sinav/s.json").write_text('[{"id": "1", "soru": "x"}]', encoding="utf-8")
    monkeypatch.setattr(kapi, "KOK", kok)
    monkeypatch.setattr(kapi, "SINAV", kok / "sinav")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(kok / "belgeler/k"), str(kok / "sinav")], check=True, capture_output=True)
    for y in ("sinav/s.json", "SINAV/S.JSON", "belgeler/../sinav/s.json", "belgeler/k/s.json"):
        with pytest.raises(kapi.SinavKilidi):
            kapi.soru_dosyasi(f"{kok}/{y}")
    for y in (f"{kok}/sinav./s.json", f"{kok}/sinav/s.json::$DATA", f"\\\\?\\{kok}\\sinav\\s.json", f"{kok}/belgeler/yok.json", f"{kok}/belgeler"):
        with pytest.raises(kapi.KapiReddi):
            kapi.soru_dosyasi(y)


@pytest.mark.parametrize("ad", ["../cikti/onayli_cevaplar", "a/b", "", "a.b", "C:x", "onay.jsonl"])
def test_cevap_dosyasi_baska_yere_yazilamaz(klasor, ad):
    with pytest.raises(kapi.KapiReddi):
        kapi.toplu_yaz(ad, [])


def test_gercek_komut_sinavi_acmaz():
    """Kilitli süreçte, gerçek proje yoluyla. Olmayan bir ad verilir, sinav/ içinde dosya aranmaz."""
    s = subprocess.run([sys.executable, str(AJANLAR / "toplu.py"), str(AJANLAR.parent / "sinav" / "olmayan-deneme.json")], capture_output=True, text=True, encoding="utf-8")
    assert s.returncode == 2 and "sinav/ ajanlara kapalı" in s.stderr
