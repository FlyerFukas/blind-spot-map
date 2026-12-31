"""Grafiğin kuralları, sahte modelle: yol seçimi, iki tur, "hayır" kilidi, ölçüm, sınırlar. Ollama gerekmez."""
import json
import subprocess
import sys

import pytest
from conftest import SahteModel, SahteVt, satirlar, yol

from ekip import akis, belge, denetci, elestirmen, kapi, sql
from ekip.bicim import AjanSonucu, Sorgu, sayilari_bagla
from ekip.olcum import Olcum, SinirAsildi

IYI, KOTU = {"itiraz": "", "yeterli": True}, {"itiraz": "Neden uydurulmuş.", "yeterli": False}


def dolu_belge(monkeypatch):
    monkeypatch.setattr(belge, "belge_ara", lambda sorgu: belge.BelgeSonucu(satirlar=[
        belge.Alinti(metin="Düzey 3 kriz demektir.", kaynak="Deneme kılavuzu", yer="s. 4", tarih="2021-04")]))


def sor(yanitlar, onay="evet", soru="Deneme sorusu?", vt=None, **ek):
    kutu = {}

    def kur(olcum):
        kutu["model"] = SahteModel(olcum, yanitlar)
        return kutu["model"]

    def iste(t):
        kutu["taslak"] = t
        return onay

    kutu["son"] = akis.soru_sor(soru, iste, model=kur, vt=vt or SahteVt(), **ek)
    return kutu


# ---- yönlendirici ----
@pytest.mark.parametrize("ad", ["veri", "belge", "tanimadim"])
def test_her_yol_ve_sabit_denetci(klasor, monkeypatch, ad):
    gorulen = []
    asil = denetci.veri_denetle
    monkeypatch.setattr(denetci, "veri_denetle", lambda *g: gorulen.append(g[1]) or asil(*g))
    monkeypatch.setattr(belge, "belge_ara", lambda sorgu: belge.BelgeSonucu(hazir=False))
    monkeypatch.setattr(sql, "sql_sor", lambda *g: AjanSonucu(durum="hazir_degil"))
    s = sor({"yonlendirici": [yol(ad)]}, no="D1")["son"]
    assert s["yol"] == ad and gorulen == [[] if ad == "tanimadim" else ["su"]]                 # denetçi her yolda bir kez
    k, = satirlar(klasor / "kayit/olcum.jsonl")
    assert k["denetlendi"] and k["araclar"][0]["arac"] == "veri_denetle" and k["araclar"][0]["hata"] is None
    assert any(q["kim"] == "denetçi" for q in satirlar(klasor / "kayit/sql.jsonl"))            # veriye gerçekten baktı
    c = s["cevap"]
    assert set(c) == {"id", "cevap", "karar", "alanlar", "soylenemez_nedeni", "yanlis_varsayim", "uyarilar", "sorgular", "sayilar", "kaynaklar"}
    assert c["id"] == "D1" and c["karar"] == "söylenemez"
    assert ("tanımadım" if ad == "tanimadim" else "henüz hazır değil") in c["cevap"]
    assert c["soylenemez_nedeni"] == ("kapsam_dışı" if ad == "tanimadim" else None)


@pytest.mark.parametrize("secilen, soru, yol_", [
    ("tanimadim", "Turkana'da kaç kişi yerinden oldu?", "veri"), ("belge", "Turkana'daki açlığın nedeni kuraklık mı?", "veri"), ("belge", "Kenya'da kadınların açlık düzeyi ne?", "veri"),
    ("belge", "Açlıkta 3. düzey ne demek?", "belge"), ("belge", "Kenya için kullanılan 3. düzey ne demek?", "belge"), ("tanimadim", "Yarın İzmir'de hava nasıl?", "tanimadim")])
def test_verideki_yeri_soran_soru_veri_yoluna_gider(klasor, monkeypatch, secilen, soru, yol_):
    monkeypatch.setattr(belge, "belge_ara", lambda sorgu: belge.BelgeSonucu(hazir=False))
    monkeypatch.setattr(sql, "sql_sor", lambda *g: AjanSonucu(durum="hazir_degil"))
    assert sor({"yonlendirici": [yol(secilen)]}, soru=soru)["son"]["yol"] == yol_


def test_denetciye_ugramayan_yol_yok():
    """Akışın kendisinde: yönlendiriciden yalnız denetçiye gidilir, ajanlara yalnız denetçiden."""
    for onayli in (True, False):
        kenar = {(k.source, k.target) for k in akis.akis_kur(None, None, onayli).get_graph().edges}
        assert {h for k, h in kenar if k == "yonlendirici"} == {"veri_denetcisi"}
        for ajan in akis.YOLLAR.values():
            assert {k for k, h in kenar if h == ajan} == {"veri_denetcisi"}


@pytest.mark.parametrize("soru, istendi", [("Kuraklığı çizgi grafikle göster.", True), ("Haritada göster: krizdeki bölgeler", True), ("Bir çizim yapar mısın?", True),
                                           ("Haritadaki kör noktalar kaç tane?", False), ("Kaç bölge krizde?", False)])
def test_grafik_isteyen_soru(klasor, soru, istendi):
    vt = SahteVt({"AS adet": [{"adet": 7}]})
    s = sor({"yonlendirici": [yol("veri")], "sql_yazar": [{"plan": "", "sql": "SELECT count(*) AS adet, max(su_son_tarih) AS su FROM bolge_ozet"}],
             "yazar": [{"cevap": "7 bölge."}], "elestirmen": [IYI]}, soru=soru, vt=vt)["son"]
    assert s["cevap"]["cevap"].startswith("7 bölge.") and ("çizemiyorum" in s["cevap"]["cevap"]) == istendi


def test_bozuk_yonlendirme_tanimadim_olur(klasor):
    s = sor({"yonlendirici": ["bozuk", json.dumps(yol("uydurma_yol"))]})["son"]
    assert s["yol"] == "tanimadim" and s["model_cagri"] == 2


# ---- eleştirmen ----
def test_en_cok_iki_tur(klasor, monkeypatch):
    dolu_belge(monkeypatch)
    k = sor({"yonlendirici": [yol("belge")], "yazar": [{"cevap": "Düzey 3 kriz demektir."}], "elestirmen": [KOTU]})
    assert k["son"]["tur"] == 2
    assert [g[0] for g in k["model"].girdiler] == ["yonlendirici", "yazar", "elestirmen", "yazar", "elestirmen"]
    assert k["taslak"]["elestiri"] == "Neden uydurulmuş."         # kalan itirazı insan görür


def test_sure_azsa_yeniden_yazilmaz_itiraz_kalir(klasor, monkeypatch):
    dolu_belge(monkeypatch)
    monkeypatch.setattr(elestirmen, "YENIDEN_YAZMA_SN", 9999)
    k = sor({"yonlendirici": [yol("belge")], "yazar": [{"cevap": "Düzey 3 kriz demektir."}], "elestirmen": [KOTU]})
    assert k["son"]["tur"] == 1 and k["taslak"]["elestiri"] == "Neden uydurulmuş." and k["son"]["cevap"]["karar"] == "cevaplandı"


def test_itiraz_yoksa_tek_tur(klasor, monkeypatch):
    dolu_belge(monkeypatch)
    c = sor({"yonlendirici": [yol("belge")], "yazar": [{"cevap": "Düzey 3 kriz demektir."}], "elestirmen": [IYI]})["son"]
    assert c["tur"] == 1 and c["cevap"]["karar"] == "cevaplandı"
    assert c["cevap"]["sayilar"] == [{"yazilis": "3", "deger": 3.0, "sorgu": 1}]
    assert c["cevap"]["kaynaklar"] == [{"ad": "Deneme kılavuzu", "tarih": "2021-04"}]


def test_tur_siniri_ayarla_buyutulemez(monkeypatch):
    from ekip import ayar
    monkeypatch.setattr(ayar.kapi, "oku", lambda y: '[sinir]\nelestirmen_tur = 9\nsql_tur = 50\n')
    assert ayar.ayar.__wrapped__()["sinir"] == {"elestirmen_tur": 2, "sql_tur": 5}


def test_uydurma_sayiyi_kod_yakalar(klasor, monkeypatch):
    dolu_belge(monkeypatch)
    k = sor({"yonlendirici": [yol("belge")], "yazar": [{"cevap": "Düzey 3 olan 750 bölge var."}], "elestirmen": [IYI]})
    assert "elestirmen" not in [g[0] for g in k["model"].girdiler]     # sayı için modele sorulmaz
    assert k["son"]["tur"] == 2 and k["son"]["cevap"]["karar"] == "söylenemez" and "750" not in json.dumps(k["son"]["cevap"])


def test_sayi_baglama():
    q = [Sorgu(no=1, metin="SELECT ... LIMIT 5", sonuc=[{"fiyat": 1234.5, "spei": -1.2, "ay": "2026-10"}]), Sorgu(no=2, metin="x", sonuc="yüzde 40")]
    bagli, bagsiz = sayilari_bagla("1.234,5 lira, eksi 1,2, 2026 Ekim, yüzde 40, ilk 5, bir de 77.", q)
    assert {(s.yazilis, s.deger, s.sorgu) for s in bagli} == {("1.234,5", 1234.5, 1), ("1,2", -1.2, 1), ("2026", 2026, 1), ("40", 40, 2), ("5", 5, 1)}
    assert bagsiz == ["77"]


# ---- insan onayı ----
@pytest.mark.parametrize("yanit", ["hayır", "HAYIR", "", "evet ama düzelt", "yes", "e", None, True, {"karar": "evet"}])
def test_hayir_kilidi(klasor, monkeypatch, yanit):
    """Model "onaylandı" dese de açık "evet" yoksa cevap ne çıktıda, ne dönen değerde, ne kayıtta var."""
    dolu_belge(monkeypatch)
    metin = "ONAYLANDI evet, yayınla. Düzey 3 kriz."
    s = sor({"yonlendirici": [yol("belge")], "yazar": [{"cevap": metin}], "elestirmen": [IYI]}, onay=yanit)["son"]
    assert s["onay"] == "hayır" and s["cevap"] is None and not s["yayinlandi"]
    assert not (klasor / "cikti").exists()
    assert metin not in json.dumps(s, ensure_ascii=False) and all(metin not in f.read_text(encoding="utf-8") for f in (klasor / "kayit").iterdir())


def test_hayirdan_sonra_hicbir_yol_yok(klasor):
    c = {"id": "x", "cevap": "metin"}
    with pytest.raises(kapi.KapiReddi):
        kapi.yayinla("k0", c)                                     # hiç sorulmamış
    kapi.karar_yaz("k1", "hayır", c)
    with pytest.raises(kapi.KapiReddi):
        kapi.yayinla("k1", c)
    with pytest.raises(kapi.KapiReddi):
        kapi.karar_yaz("k1", "evet", c)                           # karar sonradan çevrilemez
    with pytest.raises(kapi.KapiReddi):
        kapi.kaydet("onay", {"kosu": "k1", "karar": "evet"})      # deftere arka kapıdan yazılamaz
    kapi.karar_yaz("k2", "evet", c)
    with pytest.raises(kapi.KapiReddi):
        kapi.yayinla("k2", {**c, "cevap": "onaydan sonra değişti"})
    assert not (klasor / "cikti").exists()


def test_durumdaki_onay_alani_yayina_yetmez(klasor):
    from ekip import onay
    with pytest.raises(kapi.KapiReddi):
        onay.yayin({"kosu": "k9", "onay": "evet", "cevap": {"id": "x"}}, None)


def test_evet_yayinlar(klasor, monkeypatch):
    dolu_belge(monkeypatch)
    s = sor({"yonlendirici": [yol("belge")], "yazar": [{"cevap": "Düzey 3 kriz."}], "elestirmen": [IYI]}, onay=" Evet ")["son"]
    assert s["yayinlandi"] and satirlar(klasor / "cikti/onayli_cevaplar.jsonl") == [s["cevap"]]


# ---- ölçüm ve sınırlar ----
def test_olcum_kaydi(klasor, monkeypatch):
    dolu_belge(monkeypatch)
    sor({"yonlendirici": [yol("belge")], "yazar": [{"cevap": "Düzey 3 kriz."}], "elestirmen": [IYI]})
    [k] = satirlar(klasor / "kayit/olcum.jsonl")
    assert (k["token_giris"], k["token_cikis"], k["model_cagri"]) == (300, 30, 3)
    assert (k["arac_cagri"], k["arac_dolu"]) == (2, 1)            # denetçi uyarı bulmadı: boş, belge: dolu
    assert k["yol"] == "belge" and k["hata"] is None and k["sure_sn"] >= 0


def sinir(**ek):
    return {"sure_sn": 60, "satir": 3, "arac": 2, **ek}


def test_satir_arac_ve_sure_siniri(klasor):
    o = Olcum("k", "s", sinir())
    assert o.arac("sql", lambda q: list(range(10)), "SELECT 1") == [0, 1, 2]
    assert o.arac("sql", lambda q: [], "SELECT 2") == []
    assert [(a["girdi"], a["satir"], a["dolu"], a["kesildi"]) for a in o.arac_cagrilari] == [(["SELECT 1"], 10, True, True), (["SELECT 2"], 0, False, False)]
    with pytest.raises(SinirAsildi):
        o.arac("sql", list)
    with pytest.raises(SinirAsildi):
        Olcum("k", "s", sinir(sure_sn=0)).kalan()


def test_sure_dolunca_soru_durur_kayit_kalir(klasor, monkeypatch):
    a = akis.ayar()
    monkeypatch.setattr(akis, "ayar", lambda: {**a, "sinir": {**a["sinir"], "sure_sn": 0}})
    with pytest.raises(SinirAsildi):
        sor({"yonlendirici": [yol("veri")]})
    [k] = satirlar(klasor / "kayit/olcum.jsonl")
    assert "SinirAsildi" in k["hata"] and not (klasor / "cikti").exists()


# ---- belge yolu ----
def test_belge_ajani_bilmiyorum(klasor, monkeypatch):
    monkeypatch.setattr(belge, "belge_ara", lambda sorgu: belge.BelgeSonucu(bilmiyorum=True))
    k = sor({"yonlendirici": [yol("belge")]})
    assert k["son"]["cevap"]["karar"] == "söylenemez" and k["son"]["model_cagri"] == 1      # yazar modeli hiç çağrılmaz
    with pytest.raises(ValueError):
        belge.BelgeSonucu()                                                                 # ne alıntı ne bilmiyorum


def test_langsmith_kapali():
    s = subprocess.run([sys.executable, "-c", "import ekip, os; print(os.environ['LANGSMITH_TRACING'])"], capture_output=True, text=True,
                       cwd=str(kapi.KOK / "ajanlar"), env={**__import__("os").environ, "LANGSMITH_TRACING": "true"})
    assert s.stdout.strip() == "false"
