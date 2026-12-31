"""İstenen alanlar ve cevabı etkileyen uyarılar. Veritabanı ve model sahte."""
import pytest
from conftest import SahteModel, SahteVt, yol

from ekip import akis, uyari
from ekip.bicim import Sorgu, alan_kapisi, alanlara_indir
from ekip.sqlkapi import denetle
from ekip.vt import Kapsam, VtHatasi, Yer, kapsam_bul

IYI = {"itiraz": "", "yeterli": True}


def alan(ad, tip="", aciklama=""):
    return {"ad": ad, "aciklama": aciklama, "tip": tip}


def sor(sqller, vt, alanlar=(), yazar="Bilgi.", soru="Turkana'da su kaydı?", konular=("su",), **ek):
    kutu = {}

    def kur(olcum):
        kutu["m"] = SahteModel(olcum, {"yonlendirici": [yol("veri", konular)], "sql_yazar": [{"plan": "p", "sql": s} for s in sqller], "yazar": [{"cevap": yazar}], "elestirmen": [IYI], **ek})
        return kutu["m"]
    c = akis.soru_sor(soru, None, "1", model=kur, vt=vt, alanlar=list(alanlar))["cevap"]
    return c, [g for a, g in kutu["m"].girdiler if a == "sql_yazar"]


SAY = "SELECT sum(kayit_sayisi) AS kayit FROM su_kaydi WHERE il = 'Turkana'"


# ---- istenen alanlar ----
def test_cok_satir_istenen_alanlara_iner():
    s = {"satirlar": [{"il": "a", "Fiyat": 2, "ay": "2026-01-01"}, {"il": "b", "Fiyat": 2, "ay": "2026-02-01"}, {"il": None, "Fiyat": None, "ay": "2026-03-01"}], "eksik": "x"}
    assert alanlara_indir(s, [alan("il"), alan("fiyat"), alan("yok")]) == {"il": ["a", "b"], "fiyat": 2, "yok": None}
    assert alanlara_indir({"il": "a"}, [alan("il", "liste")]) == {"il": ["a"]}
    assert alanlara_indir({}, [alan("il", "liste"), alan("n")]) == {"il": None, "n": None}


def test_kapi_sorguda_olmayan_degeri_gecirmez():
    q = [Sorgu(no=1, metin="", sonuc=[{"n": 0, "ad": "x", "var": True}])]
    assert alan_kapisi({"a": 0, "b": 5, "c": ["x", "y"], "d": None, "e": "x", "f": True, "g": 1}, q) == {"a": 0, "b": None, "c": None, "d": None, "e": "x", "f": True, "g": None}


def test_eksik_alan_modele_soylenir(klasor):
    vt = SahteVt({"AS kayit_toplami": [{"kayit_toplami": 12}], "AS kayit ": [{"kayit": 12}]})
    c, tur = sor([SAY, SAY.replace("AS kayit", "AS kayit_toplami")], vt, [alan("kayit_toplami", "sayı", "toplam kayıt")], "12 kayıt.")
    assert "kayit_toplami (sayı): toplam kayıt" in tur[0] and "Şu alanların sütunu yok: kayit_toplami" in tur[1] and c["alanlar"] == {"kayit_toplami": 12}


def test_elle_yazilan_deger_alan_olmaz(klasor):
    assert denetle("SELECT 5 AS a, count(*) AS b, il AS c, NULL AS d FROM bolge_ozet").elle_yazilan() == {"a", "d"}
    sql = "SELECT 5 AS sayi, sum(kayit_sayisi) AS kayit FROM su_kaydi"
    c, tur = sor([sql], SahteVt({"5 AS sayi": [{"sayi": 5, "kayit": 12}]}), [alan("sayi"), alan("kayit")], "12 kayıt.")
    assert "elle yazılmış: sayi" in tur[1] and c["alanlar"] == {"sayi": None, "kayit": 12}


def test_tek_deger_istenirken_cok_satir(klasor):
    vt = SahteVt({"ORDER BY su_nokta_sayisi": [{"il": "a", "n": 9}], "SELECT il, su_nokta_sayisi AS n": [{"il": "a", "n": 9}, {"il": "b", "n": 3}]})
    ilk = "SELECT il, su_nokta_sayisi AS n FROM bolge_ozet"
    c, tur = sor([ilk, ilk + " ORDER BY su_nokta_sayisi DESC"], vt, [alan("il", "ad"), alan("n", "sayı")], "a ilinde 9.")
    assert "tek değer olmalı" in tur[1] and c["alanlar"]["n"] == 9 and set(c["alanlar"]) == {"il", "n"}


def test_ayri_urunlerin_fiyati_tek_sayiya_ezilmez(klasor):
    """Model tek değer için max(fiyat) yazıp duruyorsa ezilmemiş satırlar verilir, yalın adlı ürün önerilir."""
    satirlar = [{"fiyat": 200, "urun": "Milk", "pazar": "Lodwar", "ay": "2026-03-01"}, {"fiyat": 150, "urun": "Milk (camel)", "pazar": "Lodwar", "ay": "2026-03-01"}]
    vt = SahteVt({"GROUP BY urun": [{"urun": "Milk", "satir": 1}], "MAX(fiyat) AS fiyat": [{"fiyat": 200}], "SELECT fiyat, urun": satirlar, 'SELECT DISTINCT "pazar"': [{"d": "Lodwar"}], "FROM hazir.kaynak_durumu WHERE": [{"konu": "fiyat", "kaynak": "WFP", "tarih": "2026-11-01"}]})
    ez, sec = "SELECT max(fiyat) AS fiyat FROM pazar_fiyati WHERE pazar = 'Lodwar'", "SELECT fiyat, urun FROM pazar_fiyati WHERE pazar = 'Lodwar'"
    c, tur = sor([ez, sec, ez], vt, [alan("fiyat", "sayı")], "Süt 200, deve sütü 150.", "Lodwar'da süt fiyatı?", ("fiyat",))
    assert "urun = 'Milk'" in tur[2] and c["alanlar"] == {"fiyat": [200, 150]}


def test_baska_donemin_degeri_ve_yanlis_tur_cevap_olmaz(klasor):
    """Mart sorulurken en_yeni süzülmüş, sayı istenen alana ürün adı konmuş: düzeltilir, düzelmezse null döner."""
    ortak = {"GROUP BY urun": [{"urun": "Milk", "satir": 1}], 'SELECT DISTINCT "pazar"': [{"d": "Lodwar"}], "FROM hazir.kaynak_durumu WHERE": [{"konu": "fiyat", "kaynak": "WFP", "tarih": "2026-11-01"}],
             "AS ilk_gun": [{"ilk_gun": "2024-01-01", "son_gun": "2026-11-30"}]}
    vt = SahteVt({"BETWEEN CAST('2026-03-01' AS DATE) AND CAST('2026-03-31' AS DATE) AND urun": [{"fiyat": 200}], "SELECT urun AS fiyat": [{"fiyat": "Milk"}], "SELECT fiyat": [{"fiyat": 999}], **ortak})
    son, ad = "SELECT fiyat FROM pazar_fiyati WHERE pazar = 'Lodwar' AND en_yeni", "SELECT urun AS fiyat FROM pazar_fiyati WHERE pazar = 'Lodwar' AND ay = DATE '2026-03-01'"
    dogru = "SELECT fiyat FROM pazar_fiyati WHERE pazar = 'Lodwar' AND ay BETWEEN DATE '2026-03-01' AND DATE '2026-03-31' AND urun = 'Milk'"
    soru = "Lodwar'da Mart 2026'da süt fiyatı?"
    c, tur = sor([son, ad, dogru], vt, [alan("fiyat", "sayı")], "200.", soru, ("fiyat",))
    assert "ay BETWEEN DATE '2026-03-01'" in tur[1] and "fiyat sayı olmalı" in tur[2] and c["alanlar"] == {"fiyat": 200}
    for hep in (son, ad):
        c, _ = sor([hep], vt, [alan("fiyat", "sayı")], "999.", soru, ("fiyat",))
        assert c["karar"] == "söylenemez" and c["alanlar"] == {"fiyat": None}


def test_pazar_adi_il_sutununa_yazilirsa_duzelir(klasor):
    vt = SahteVt({"GROUP BY urun": [{"urun": "Milk", "satir": 1}], "SELECT fiyat": [{"fiyat": 200, "ay": "2026-03-01"}], "FROM hazir.kaynak_durumu WHERE": [{"konu": "fiyat", "kaynak": "WFP", "tarih": "2026-11-01"}],
                  'SELECT DISTINCT "pazar"': [{"d": "Lodwar"}]})
    c, tur = sor(["SELECT fiyat FROM pazar_fiyati WHERE il = 'Lodwar'"], vt, yazar="200.", soru="Lodwar'da süt fiyatı?", konular=("fiyat",))
    assert len(tur) == 1 and "WHERE pazar = 'Lodwar'" in c["sorgular"][0]["metin"]


def test_yeri_suzmeyen_sorgu_duzeltilir(klasor):
    vt = SahteVt({"SUM(kayit_sayisi) AS kayit FROM hazir.su_kaydi WHERE": [{"kayit": 12}], "SUM(kayit_sayisi) AS kayit FROM": [{"kayit": 999}]})
    c, tur = sor(["SELECT sum(kayit_sayisi) AS kayit FROM su_kaydi", SAY], vt, yazar="12 kayıt.")
    assert "il = 'Turkana'" in tur[1].split("NEDEN")[1] and c["alanlar"] == {"kayit": 12}


def test_urun_adinin_basi_sayilir():
    vt = SahteVt({"GROUP BY urun": [{"urun": u, "satir": 1} for u in ("Butter (cow milk)", "Milk", "Milk (camel)")]})
    assert kapsam_bul(vt, "Lodwar'da sütün fiyatı?", ["fiyat"]).urunler == ["Milk", "Milk (camel)"]


def test_yan_yana_fiyat_sutunu_reddedilmez():
    from types import SimpleNamespace

    from ekip.sql import ipucu
    s = SimpleNamespace(temiz=denetle("SELECT max(fiyat) FILTER (WHERE pazar = 'A') AS a, max(fiyat) FILTER (WHERE pazar = 'B') AS b FROM pazar_fiyati WHERE en_yeni"), satirlar=[{}])
    assert not ipucu(s, "A ile B fiyatı?", [alan("a")]) and ipucu(s, "A ile B fiyatı?")


@pytest.mark.parametrize("ek", [{"denetci": [{"istenen": "x", "tur": "neden_ya_da_etki"}]}, {}])
def test_soylenemezse_alanlar_null(klasor, ek):
    """Hem denetçinin "söylenemez" kararı hem boş dönen sorgu: 0 değil null."""
    c, _ = sor([SAY], SahteVt({"SUM(kayit_sayisi) AS kayit FROM": [{"kayit": None}]}), [alan("kayit", "sayı"), alan("iller", "liste")], **ek)
    assert c["karar"] == "söylenemez" and c["alanlar"] == {"kayit": None, "iller": None}


# ---- hazir.veri_uyarisi ----
def satir(aciklama, tur="gelecek_tarih", **ek):
    return {"ulke": "Kenya", "il": "Turkana", "bolge_no": None, "konu": "su", "kaynak": "WPdx", "donem": None, "uyari_turu": tur, "aciklama": aciklama, "satir_sayisi": 3, **ek}


def test_temizlik_uyarisi_cevapta_ve_semada(klasor):
    vt = SahteVt({"FROM hazir.veri_uyarisi": [satir("Turkana'da 3 kayıt 2051 yılına yazılmıştı, elendi"), satir("GRID3 kaydı elendi.", kaynak="GRID3")], "SUM(kayit_sayisi) AS kayit FROM": [{"kayit": 12}]})
    c, _ = sor([SAY], vt, yazar="12 kayıt.")
    assert "Dikkat: Turkana'da 3 kayıt 2051 yılına yazılmıştı, elendi." in c["cevap"] and "GRID3 kaydı" not in c["cevap"]     # cevap yalnız WPdx'ten
    assert c["uyarilar"][0] == {"sorun": "gelecek_tarih", "konu": "su", "yer": "Turkana, Kenya", "aciklama": "Turkana'da 3 kayıt 2051 yılına yazılmıştı, elendi"}
    assert any(s["yazilis"] == "2051" for s in c["sayilar"])
    q = next(q for q in vt.sorulan if "hazir.veri_uyarisi" in q)
    assert "ulke IN ('Kenya')" in q and "'su', 'sınır'" in q and "il = 'Turkana'" in q


def test_gorunum_yokken_sessiz_baska_hatada_not(klasor):
    class Yok(SahteVt):
        mesaj = 'relation "hazir.veri_uyarisi" does not exist'

        def _cek(self, sql, en_cok, sure):
            if "veri_uyarisi" in sql:
                raise VtHatasi(self.mesaj)
            return super()._cek(sql, en_cok, sure)
    ozel = {"SUM(kayit_sayisi) AS kayit FROM": [{"kayit": 12}]}
    c, _ = sor([SAY], Yok(ozel), yazar="12 kayıt.")
    assert c["karar"] == "cevaplandı" and "uyarıları okunamadı" not in c["cevap"]
    Yok.mesaj = 'column "il" does not exist'
    c, _ = sor([SAY], Yok(ozel), yazar="12 kayıt.")
    assert c["karar"] == "cevaplandı" and "uyarıları okunamadı" in c["cevap"]


OLCU = "2026-12-30"


TURKANA, KENYA = Kapsam(["Kenya"], [Yer("Turkana", "il", ["Kenya"])]), Kapsam(["Kenya"])
FIYAT = {"konu": "fiyat", "kaynak": "WFP", "satir_sayisi": 1}
KASIM = [{"ay": "2026-11-01", "n": 5, "pazar": "Lodwar", "urun": "Maize"}]


@pytest.mark.parametrize("ek, donem, sonuc, sorgu, k, beklenen", [
    ({}, None, [{"n": 5}], "", TURKANA, True), ({"kaynak": "GRID3"}, None, [{"n": 5}], "", TURKANA, False), ({"kaynak": "birden çok su kaynağı"}, None, [{"n": 5}], "", TURKANA, True),
    # bilinen: yalnız sayıyı etkiliyorsa
    ({"uyari_turu": "bilinen"}, None, [{"n": 5}], "", TURKANA, True), ({"uyari_turu": "bilinen"}, None, [{"ad": "x"}], "", TURKANA, False), ({"uyari_turu": "bilinen"}, None, [], "", TURKANA, False),
    ({"uyari_turu": "bilinen"}, None, [{"il": "Garissa", "n": 5}], "SELECT il, kayit", KENYA, False), ({"uyari_turu": "bilinen"}, None, [{"n": 5}], "SELECT COUNT(*)", KENYA, True),
    ({"uyari_turu": "bilinen", "aciklama": "Bilinen kusur, boş tarih: 3 su kaydının tarihi boş"}, None, [{"t": "2024-01-01"}], "MAX(en_yeni_tarih)", TURKANA, True), ({"uyari_turu": "bilinen", "il": None}, None, [{"n": 5}], "", TURKANA, False),
    ({**FIYAT, "uyari_turu": "bilinen", "aciklama": "Bilinen kusur, boş değer: 3 fiyat satırı boş"}, None, KASIM, "", TURKANA, False),
    ({**FIYAT, "uyari_turu": "bilinen", "aciklama": "Bilinen kusur, ani fiyat değişimi: Lodwar pazarında Maize için 1 fiyat"}, None, KASIM, "", TURKANA, True),
    ({"uyari_turu": "bilinen", "konu": "sınır", "kaynak": "OCHA"}, None, [{"n": 5}], "SELECT COUNT(*)", TURKANA, False),
    # dönem
    ({**FIYAT, "donem": "2024-03-01"}, None, KASIM, "", TURKANA, False), ({**FIYAT, "donem": "2026-11-01"}, None, KASIM, "", TURKANA, True), ({**FIYAT, "donem": "2025-11-01"}, None, KASIM, "yillik_degisim", TURKANA, True),
    ({**FIYAT, "donem": "2024-03-01"}, None, [{"n": 5}], "", TURKANA, False), ({**FIYAT, "donem": "2024-03-01"}, ("2024-03-01", "2024-03-31"), [], "", TURKANA, True),
    ({**FIYAT, "donem": "2026-12-01"}, None, KASIM, "", TURKANA, False), ({**FIYAT, "donem": "2026-12-01", "satir_sayisi": 4}, None, KASIM, "", TURKANA, True),       # donem en yenisi, ötekiler daha eski
    ({**FIYAT, "donem": "2024-05-01", "satir_sayisi": 4, "aciklama": "Boş (2024-01 ile 2024-05 arası)"}, ("2023-01-01", "2023-12-31"), [], "", TURKANA, False),
    ({"donem": "2012-03-01"}, None, [{"n": 5}], "", TURKANA, True), ({"donem": "2012-03-01"}, ("2020-01-01", "2020-12-31"), [{"n": 5}], "", TURKANA, False),
    # pazar, ürün, kaydın yönü, sınır
    ({**FIYAT, "aciklama": "Lodwar pazarında Maize için 2 fiyat"}, None, KASIM, "", TURKANA, True), ({**FIYAT, "aciklama": "Kakuma pazarında Maize için 2 fiyat"}, None, KASIM, "", TURKANA, False), ({**FIYAT, "aciklama": "Lodwar pazarında Beans için 2 fiyat"}, None, KASIM, "", TURKANA, False),
    ({"aciklama": "3 su kaydının tarihi boş"}, None, [{"n": 5}], "SELECT SUM(kayit_sayisi)", TURKANA, False), ({"aciklama": "3 su kaydının tarihi boş"}, None, [{"t": "2024-01-01"}], "SELECT MAX(en_yeni_tarih)", TURKANA, True),
    ({"kaynak": "OCHA", "konu": "sınır", "il": None}, None, [{"n": 5}], "", TURKANA, False), ({"kaynak": "OCHA", "konu": "sınır"}, None, [{"n": 5}], "", TURKANA, True)])
def test_yalniz_cevabi_etkileyen(ek, donem, sonuc, sorgu, k, beklenen):
    assert uyari.etkiler({**satir("x"), **ek}, donem, sonuc, ["WPdx", "WFP"], sorgu, k, OLCU) == beklenen


def test_ayni_tur_tek_satira_iner():
    r = [satir(f"{i} kayıt", il=f"il{i}", satir_sayisi=i) for i in range(1, 6)] + [satir(f"Bilinen kusur, boş tarih: {i}", "bilinen", il=f"il{i}") for i in range(3)]
    a, b = uyari.sec(r, [{"il": "il2"}], KENYA)
    assert a["il"] == "il2" and a["ayni_turden_baska"] == 4 and b["uyari_turu"] == "bilinen"          # cevapta geçen il başta, bilinen sonda
    assert uyari.uyariya(a, ["su"]).aciklama == "il2, Kenya: 2 kayıt. Aynı türden 4 uyarı daha var"


@pytest.mark.parametrize("tur, aciklama, sorun", [("birim_tutarsız", "", "birim_tutarsız"), ("gelecek tarih", "", "gelecek_tarih"), ("elendi", "Aynı kayıt iki kez, çift yazılmış.", "çift_kayıt"), ("bilinen", "Bilinen kusur, olası kopya: 3 kayıt", "çift_kayıt"), ("toplu tarih", "", "toplu_aktarım_tarihi"), ("sıfır değer", "", "boş_yerine_sıfır"), ("bilinen", "Bilinmez.", "değer_sınır_dışı")])
def test_uyari_turu_semaya_cevrilir(tur, aciklama, sorun):
    assert uyari.sorun_bul(tur, aciklama) == sorun


# ---- değerin kendisi kuşkulu ----
def test_bir_ayda_sicrama(klasor):
    komsu = {"pazar": "Lodwar", "urun": "Maize", "tur": "perakende", "kaynak": "WFP", "para": "KES", "ay": "2026-10-01", "fiyat": 900, "onceki": 60, "onceki_ay": "2026-09-01", "sonraki": None, "sonraki_ay": None}
    vt = SahteVt({"AS onceki_ay": [komsu, {**komsu, "urun": "Beans"}], "SELECT fiyat": [{"fiyat": 900, "ay": "2026-10-01", "pazar": "Lodwar", "urun": "Maize", "para": "KES"}],
                  'SELECT DISTINCT "pazar"': [{"d": "Lodwar"}], "FROM hazir.kaynak_durumu WHERE": [{"konu": "fiyat", "kaynak": "WFP", "tarih": "2026-11-01"}]})
    c, _ = sor(["SELECT fiyat FROM pazar_fiyati WHERE pazar = 'Lodwar'"], vt, [alan("fiyat", "sayı")], "900 KES.", "Lodwar'da fiyat?", ("fiyat",))
    assert c["uyarilar"][0]["sorun"] == "birim_tutarsız" and "2026-09 için 60, 2026-10 için 900 KES" in c["cevap"].split("Dikkat: ")[1] and "Beans" not in c["cevap"]
    assert c["alanlar"] == {"fiyat": 900}
    u, _ = uyari.cevabi_denetle(vt, "SELECT fiyat FROM hazir.pazar_fiyati", [{"en_dusuk": 12}], Kapsam(["Kenya"], [Yer("Lodwar", "pazar", ["Kenya"])]), None, lambda g: "")
    assert not u                                                        # cevapta geçmeyen değerin sıçraması söylenmez


def test_iki_para_birimi_tutmuyor(monkeypatch):
    vt = SahteVt({"WITH kurlar": [{"pazar": "Lodwar", "urun": "Maize", "ay": "2026-10-01", "fiyat": 900, "para": "KES", "dolar": 0.5, "kur": 129}]})
    monkeypatch.setattr(uyari, "sema", lambda vt: {"pazar_fiyati": {"fiyat_dolar": ("numeric", "")}})
    u, q = uyari.cevabi_denetle(vt, "SELECT fiyat FROM hazir.pazar_fiyati", [{"fiyat": 900, "ay": "2026-10-01", "pazar": "Lodwar"}], Kapsam(["Kenya"]), None, lambda g: "")
    assert u[0].sorun == "birim_tutarsız" and "900 KES ile 0.5 dolar" in u[0].aciklama and "129" in u[0].aciklama and q
    u, _ = uyari.cevabi_denetle(SahteVt(), "SELECT fiyat FROM hazir.pazar_fiyati", [{"fiyat": 9, "para": "SOS"}, {"fiyat": 8, "para": "SLS"}], Kapsam(["Somali"]), None, lambda g: "")
    assert "SLS, SOS" in u[0].aciklama


def test_bos_il_ve_ayni_gun(klasor):
    vt = SahteVt({"HAVING COUNT(su_nokta_sayisi) = 0": [{"ulke": "Kenya", "il": "Turkana", "bolge": 9}],
                  "HAVING MIN(en_eski_tarih)": [{"ulke": "Kenya", "il": "Turkana", "kaynak": "WPdx", "gun": "2023-03-23", "kayit": 14}], "SUM(kayit_sayisi) AS kayit FROM hazir.su_kaydi WHERE il": [{"kayit": 14}]})
    c, _ = sor([SAY], vt, yazar="14 kayıt.")
    assert {"eksik_satır", "toplu_aktarım_tarihi"} <= {u["sorun"] for u in c["uyarilar"]} and "bütün bölgelerde su noktası kaydı boş" in c["cevap"] and "WPdx, 14 kayıt, 2023-03-23" in c["cevap"]
