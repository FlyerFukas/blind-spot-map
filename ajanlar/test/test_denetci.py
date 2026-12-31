"""Veri denetçisi: yer bulma, uyarılar, "veri bunu söyleyemez" kararı. Bozuk satırlar sahte bağlantıyla verilir."""
import re
from types import SimpleNamespace

import pytest
from conftest import SahteVt

from ekip import denetci
from ekip.bicim import Sorun
from ekip.vt import kapsam_bul


def bak(soru, konular=("su",), ozel=None, tur="kayitta_yazan", yol="veri", ulkeler=()):
    vt = SahteVt(ozel)
    sorulan = []
    model = SimpleNamespace(sor=lambda *g: sorulan.append(g) or SimpleNamespace(tur=tur))
    s = denetci.veri_denetle(soru, list(konular), list(ulkeler), yol, SimpleNamespace(vt=vt, model=model, kapsam=None))
    return s, vt, sorulan


# ---- yer ----
@pytest.mark.parametrize("soru, yer, ulke, bilinmeyen", [
    ("Turkana'da kaç kayıt var?", ["Turkana"], ["Kenya"], []), ("Turkanada kaç kayıt var?", ["Turkana"], ["Kenya"], []),
    ("Lower Juba'daki kuyular", ["Lower Juba"], ["Somali"], []), ("Kenya'nın Turkana ilinde", ["Turkana"], ["Kenya"], []),
    ("Somali'de Turkana var mı?", [], ["Somali"], ["Turkana"]), ("Sudan'da açlık", [], [], ["Sudan"]), ("FEWS NET'e göre Ekim'de WFP'nin fiyatı", [], [], []),
    ("En eski kayıt nerede?", [], [], [])])
def test_yer_kodla_bulunur(soru, yer, ulke, bilinmeyen):
    k = kapsam_bul(SahteVt(), soru, ["su"])
    assert ([y.ad for y in k.yerler], k.ulkeler, k.bilinmeyen) == (yer, ulke, bilinmeyen)


# ---- uyarılar ----
def sira(gorunum, konu, sorun):
    """Kontrolün sorgudaki sütun numarası."""
    kontroller = next(k for g, _, k in denetci.KONTROLLER[konu] if g == gorunum)
    return next(i for i, k in enumerate(kontroller) if k.sorun == sorun)


@pytest.mark.parametrize("konu, gorunum, sorun", [(konu, g, k.sorun) for konu, plan in denetci.KONTROLLER.items() for g, _, ks in plan for k in ks])
def test_her_bozukluk_uyari_olur(konu, gorunum, sorun):
    """Görünümden bozuk satır dönünce doğru adla, sayısı ve örneğiyle uyarı çıkar, sayının sorgusu da verilir."""
    i = sira(gorunum, konu, sorun)
    satir = {"t": 40, **{f"n{j}": 0 for j in range(12)}, f"n{i}": 7, f"o{i}": "Örnek yer"}
    s, _, _ = bak("Turkana'da durum?", [konu], {f"AS t, ": lambda sql: [satir] if re.search(rf"AS [no]\d+ FROM hazir\.{gorunum}\b", sql) else [{"t": 0, **{f"n{j}": 0 for j in range(12)}}]})
    u, = s.satirlar
    assert u.sorun == sorun and u.konu == konu and u.yer == "Turkana" and sorun in Sorun.__args__
    assert "{" not in u.aciklama and ("7" in u.aciklama or "Örnek" in u.aciklama or sorun == "tek_kurum")
    assert any(q.sonuc[0].get(sorun, {}).get("adet") == 7 for q in s.sorgular if isinstance(q.sonuc[0], dict))


def test_temiz_veride_uyari_yok_not_var():
    s, vt, _ = bak("Turkana'da açlık?", ["açlık"], {"gozlem_ayi) AS son": [{"bas": "2026-10-01", "son": "2026-10-01"}]})
    assert not s.satirlar and s.notlar == ["Açlık düzeyi Ekim 2026 gözlemidir, bugünün ölçümü değildir."]
    assert all("il = 'Turkana'" in q for q in vt.sorulan if "AS t, " in q)              # yalnız sorulan yere bakar


def test_konu_yoksa_dordune_de_bakar():
    _, vt, _ = bak("Durum nedir?", [])
    for g in ("bolge_ozet", "su_kaydi", "kuraklik_aylik", "pazar_fiyati"):
        assert any(f"FROM hazir.{g}" in q and "AS t, " in q for q in vt.sorulan), g


def test_kayit_yoklugu_su_yok_demek_degil():
    s, _, _ = bak("Turkana'da su var mı?", tur="suyun_bugunku_hali")
    assert s.soylenemez == "kayıt_yokluğu" and "su yok demek değildir" in s.aciklama
    assert "su yok demek değildir" in s.notlar[0]


# ---- veri bunu söyleyemez ----
@pytest.mark.parametrize("tur, neden", [("neden_ya_da_etki", "neden_iddiası"), ("gelecek", "gelecek_tahmini"), ("olsaydi", "karşı_olgu"), ("tek_kisi_ya_da_aile", "kişi_düzeyi"),
                                        ("veride_olmayan_konu", "konu_veride_yok"), ("veride_olmayan_ayrim", "kaynak_kapsamıyor"), ("bes_ulke_disi", "kapsam_dışı"), ("kaydi_olmayan_yerin_hali", "kayıt_yokluğu"), ("kayitta_yazan", None)])
def test_soru_turu(tur, neden):
    s, _, _ = bak("Turkana'da bu neden böyle?", tur=tur)
    assert s.soylenemez == neden and bool(s.aciklama) == bool(neden)


@pytest.mark.parametrize("soru, neden", [("Turkana'da açlık kuraklık yüzünden mi arttı?", "neden_iddiası"), ("Turkana'da kuyuların bozulması açlığa yol açtı mı?", "neden_iddiası"),
                                         ("Turkana'da kaç kişi açlık yüzünden öldü?", "konu_veride_yok"), ("Turkana'da açlık ve kuraklık olan yerde kaç hasta var?", "konu_veride_yok")])
def test_veride_olan_iki_konunun_bagi(soru, neden):
    s, _, _ = bak(soru, tur="veride_olmayan_konu")
    assert s.soylenemez == neden


def test_kuraklik_turu_veride_ayrilmaz():
    s, _, sorulan = bak("Tarımsal kuraklık en sık hangi ülkelerde?", ["kuraklık"])
    assert s.soylenemez == "kaynak_kapsamıyor" and "SPEI" in s.aciklama and not sorulan


def test_kayit_olaydan_eski():
    veri = {"su_son_tarih) AS son": [{"bas": "2015-01-01", "son": "2019-05-01"}]}
    s, _, _ = bak("2024 selinden sonra Turkana'daki kuyular çalışıyor mu?", ozel=veri, tur="suyun_bugunku_hali")
    assert s.soylenemez == "kayıtlar_olaydan_eski" and "Mayıs 2019" in s.aciklama
    s, _, _ = bak("2018 yılında Turkana'daki kuyular çalışıyor muydu?", ozel=veri, tur="suyun_bugunku_hali")
    assert s.soylenemez is None


@pytest.mark.parametrize("soru, neden", [("2009 yılında Turkana'da su kaydı var mı?", "dönem_yok"), ("Mart 2030'da Turkana'da kaç kayıt olur?", "gelecek_tahmini"), ("2020 yılında Turkana'da kaç kayıt var?", None)])
def test_donem_kodla_denetlenir(soru, neden):
    s, _, _ = bak(soru, ozel={"AS ilk_gun": [{"ilk_gun": "2011-01-01", "son_gun": "2025-01-24"}]})
    assert s.soylenemez == neden


@pytest.mark.parametrize("soru, d", [("Ocak 2024'te fiyat", ("2024-01-01", "2024-01-31")), ("2024 yılının Ocak ayında fiyat", ("2024-01-01", "2024-01-31")), ("2024'te fiyat", ("2024-01-01", "2024-12-31")),
                                     ("Mart 2024 ile Şubat 2025 arası", ("2024-03-01", "2025-02-28")), ("Kaç bölge var?", None), ("2589 bölge", None)])
def test_donem(soru, d):
    assert denetci.donem(soru) == d


def test_bilinmeyen_ulkede_model_sorulmaz():
    s, _, sorulan = bak("Sudan'da kaç kuyu var?")
    assert s.soylenemez == "kapsam_dışı" and not sorulan


def test_ilgisiz_soruda_uyari_eklenmez_ama_bakilir():
    s, vt, _ = bak("Hidrolojik kuraklık nedir?", ["kuraklık"], yol="belge")
    assert not s.satirlar and not s.notlar and any("AS t, " in q for q in vt.sorulan)
