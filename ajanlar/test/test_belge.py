"""Belge ajanı, modelsiz: sözlük, kavram denetimi, iki aramanın birleşmesi, cümle seçimi, izin listesi. Gerçek dizin kullanılır."""
import json

import pytest
from conftest import SahteModel, SahteVt, yol

from ekip import akis, arama, belge, kapi
from ekip.model import ModelKapali

if belge.imza(belge.metinler()) != "80a45ea2837f2c3ce01b7bfd53428462bbee17b6a1f111243b8a9ee9c68fa69e":
    pytest.skip("belge metinleri depoda yok, bu testler bizim seçtiğimiz bölümlerle yazıldı", allow_module_level=True)

SOZLUK = belge._sozluk()
PARCALAR, VEKTORLER = belge._dizin()


class BelgeModeli(SahteModel):
    """SahteModel'e cümle seçme işini ekler."""

    def _cagir(self, mesajlar, sema, sure):
        if "aranan" not in sema["properties"]:
            return super()._cagir(mesajlar, sema, sure)
        self.girdiler.append(("belge_secici", mesajlar[-1]["content"]))
        return json.dumps(self.yanitlar["belge_secici"][0]), 100, 10


@pytest.fixture
def gomme(monkeypatch):
    """Soru, başlığı verilen bölümle aynı yöne bakar. Kaç kez çağrıldığı da görülür."""
    cagri = []

    def kur(baslik):
        i = next(i for i, p in enumerate(PARCALAR) if baslik in p.baslik)
        monkeypatch.setattr(belge, "gom", lambda m: cagri.append(m) or [VEKTORLER[i]])
        return cagri
    return kur


def sor(soru, secim, yazar="Cevap."):
    kutu = {}

    def kur(olcum):
        kutu["m"] = BelgeModeli(olcum, {"yonlendirici": [yol("belge")], "belge_secici": [secim], "yazar": [{"cevap": yazar}],
                                        "elestirmen": [{"itiraz": "", "yeterli": True}]})
        return kutu["m"]
    kutu["son"] = akis.soru_sor(soru, lambda t: kutu.update(taslak=t["cevap"]) or "hayır", model=kur, vt=SahteVt())
    return kutu


def gecenler(soru):
    c = arama.coz(soru, SOZLUK)
    return {p.baslik for p in PARCALAR if not arama.eksikler(c, p.metin, f"{p.baslik}\n{p.kaynak}")}


# ---- kod kararı ----
@pytest.mark.parametrize("soru, baslik", [
    ("Temel su hizmeti için gidiş dönüş en çok kaç dakika?", "The new JMP ladder for drinking water services"),
    ("SINIRLI SU HİZMETİ NEDİR?", "The new JMP ladder for drinking water services"),
    ("Açlıkta 4. düzey ne demek?", "IPC/CH acute food insecurity phase description and response objectives"),
    ("Tarımsal ile hidrolojik kuraklığın farkı nedir?", "Definition and different types of drought"),
    ("Kıtlık için hanelerin yüzde kaçı 5. düzeyde olmalı?", "Famine and Famine Likely area classification")])
def test_turkce_soru_ingilizce_bolumu_bulur(soru, baslik):
    assert baslik in gecenler(soru)


@pytest.mark.parametrize("soru, eksik", [
    ("JMP'ye göre kişi başına günde kaç litre su gerekir?", "litre"), ("İçme suyunda izin verilen arsenik kaç mikrogram?", "mikrogram"),
    ("SPEI kuraklık göstergesi nasıl hesaplanır?", "spei"), ("Açlıkta 7. düzey nedir?", "7"), ("Hidrolojik kuraklığın maliyeti nedir?", "maliyeti")])
def test_yakin_ama_cevapsiz_soruda_model_cagrilmaz(monkeypatch, soru, eksik):
    monkeypatch.setattr(belge, "gom", lambda m: pytest.fail("model çağrıldı"))
    s = belge.belge_ara(soru)
    assert s.bilmiyorum and not s.satirlar and eksik in s.aciklama


def test_metni_alinmayan_belge_soylenir():
    assert "WPdx" in belge.belge_ara("WPdx standardında zorunlu alanlar hangileri?").aciklama
    assert "FEWS NET" in belge.belge_ara("FEWS NET senaryoyu nasıl kurar?").aciklama


def test_su_kelimesi_baska_kelimeyi_yutmaz():
    c = arama.coz("Sudan'da süre ne kadar sürüyor?", SOZLUK)
    assert "su" not in c.kavramlar and "sudan" not in c.kavramlar and c.sayi_ister


def test_sayi_isteyen_soruya_sayisiz_metin_yetmez():
    c = arama.coz("Kuraklık kaç gün sürer?", SOZLUK)
    assert "sayı" in arama.eksikler(c, "Drought lasts many days.", "40") and not arama.eksikler(c, "Drought lasts 40 days.", "")


# ---- iki arama birlikte ----
def test_birlestirme_iki_aramayi_da_sayar():
    assert arama.birlestir([3, 1, 0], [0.1, 0.9, 0.5])[0] == 1          # ikisinde de iyi olan başta
    assert arama.birlestir([0, 0, 0], [0.1, 0.9, 0.5]) == [1, 2, 0]     # kelime bulamazsa anlam yeter
    assert arama.birlestir([0, 2, 0], [0, 0, 0]) == [1]


def test_uzak_bolum_aday_olmaz(monkeypatch):
    monkeypatch.setattr(belge, "gom", lambda m: [[-x for x in VEKTORLER[0]]])
    assert belge.belge_ara("Hidrolojik kuraklık romanı nedir?").bilmiyorum              # tanınmayan kelime var: uzaksa konu dışı
    assert belge.belge_ara("Nedir?").bilmiyorum                                          # hiç kavram yok
    assert belge.belge_ara("Faz 3 ne demek?").satirlar                                   # her kelimesi bölümde bulunan kısa soru elenmez
    assert belge.belge_ara("Faz 7 ne demek?").bilmiyorum


def test_en_cok(gomme):
    gomme("different types")
    assert len(belge.belge_ara("Kuraklık nedir?", 2).satirlar) == 2 and len(belge.belge_ara("Kuraklık nedir?").satirlar) == 5


# ---- cümle seçimi ----
def test_yalniz_secilen_cumle_kaynagi_ve_yeriyle_gider(klasor, gomme):
    gomme("different types")
    k = sor("Hidrolojik kuraklık nedir?", {"aranan": "tanım", "cumleler": [7], "cevap_var": True}, "Su kaynaklarında eksiklik olmasıdır.")
    q, = k["taslak"]["sorgular"]                               # denetçi baktı ama belge cevabına su uyarısı eklenmedi
    assert q["metin"] == "belge: FAO, kuraklık riski yönetimi kılavuzu (Batı Balkanlar) 2018, s. 2, Definition and different types of drought"
    assert q["sonuc"] == "Hydrological drought happens when deficiencies arise in the surface and subsurface water supplies."
    assert k["taslak"]["kaynaklar"] == [{"ad": "FAO, kuraklık riski yönetimi kılavuzu (Batı Balkanlar) 2018", "tarih": "2018"}]
    assert k["taslak"]["karar"] == "cevaplandı" and k["son"]["cevap"] is None


@pytest.mark.parametrize("secim", [{"cumleler": [], "cevap_var": True}, {"cumleler": [1], "cevap_var": False}, {"cumleler": [99, 0, -1], "cevap_var": True}])
def test_model_secemezse_bilmiyorum(klasor, gomme, secim):
    gomme("different types")
    k = sor("Hidrolojik kuraklık nedir?", {"aranan": "x", **secim})
    assert k["taslak"]["karar"] == "söylenemez" and k["taslak"]["soylenemez_nedeni"] == "konu_veride_yok" and k["son"]["model_cagri"] == 2


def test_yanlis_secimi_kod_geri_cevirir(klasor, gomme):
    """Soru dakika istiyor, model dakikasız bir cümle seçiyor."""
    gomme("ladder")
    s = belge.belge_ara("Temel su hizmeti için gidiş dönüş kaç dakika?")
    cumleler = [c for a in s.satirlar for c in a.metin.splitlines()]
    yanlis = next(i for i, c in enumerate(cumleler, 1) if "SURFACE WATER" in c)
    k = sor("Temel su hizmeti için gidiş dönüş kaç dakika?", {"aranan": "dakika", "cumleler": [yanlis], "cevap_var": True})
    assert k["taslak"]["karar"] == "söylenemez"


# ---- dizin ve izin ----
def test_eski_dizin_durdurur(monkeypatch):
    monkeypatch.setattr(belge, "metinler", lambda: ["ad: x\n\n[s. 1 | y]\nDeğişti.\n"])
    with pytest.raises(ModelKapali, match="belge_dizini_kur"):
        belge.belge_ara("Kuraklık nedir?")
