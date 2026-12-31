"""SQL kod kapısı ve SQL ajanı. Model ve veritabanı sahte, kapı gerçek."""
import json

import pytest
from conftest import SahteModel, SahteVt, satirlar, yol

from ekip import akis, sqlkapi
from ekip.sqlkapi import SqlReddi, denetle

IYI = {"itiraz": "", "yeterli": True}


# ---- kapı ----
@pytest.mark.parametrize("sql", [
    # yazma ve yapı değiştirme
    "INSERT INTO bolge_ozet VALUES (1)", "UPDATE hazir.bolge_ozet SET il = 'x'", "DELETE FROM bolge_ozet", "MERGE INTO bolge_ozet b USING su_kaydi s ON true WHEN MATCHED THEN DELETE",
    "DROP VIEW hazir.bolge_ozet", "CREATE TABLE x AS SELECT * FROM bolge_ozet", "ALTER TABLE x ADD y int", "TRUNCATE hazir.bolge_ozet", "GRANT ALL ON hazir.bolge_ozet TO public",
    "SELECT * INTO yeni FROM bolge_ozet", "WITH x AS (DELETE FROM bolge_ozet RETURNING *) SELECT * FROM x", "WITH x AS (INSERT INTO t SELECT 1 RETURNING *) SELECT * FROM x, bolge_ozet",
    "COPY bolge_ozet TO '/tmp/x'", "COPY (SELECT 1) TO PROGRAM 'sh'", "SELECT * FROM bolge_ozet FOR UPDATE",
    # birden çok komut
    "SELECT 1 FROM bolge_ozet; DROP TABLE x", "SELECT 1 FROM bolge_ozet; SELECT 2 FROM bolge_ozet", "SELECT 1 FROM bolge_ozet;;SET role kornokta", "/* */; SELECT il FROM bolge_ozet; DELETE FROM x",
    # komutlar
    "SET ROLE kornokta", "RESET ALL", "BEGIN", "DO $$ BEGIN END $$", "CALL x()", "EXPLAIN ANALYZE SELECT * FROM bolge_ozet", "SHOW ALL", "VALUES (1)", "LISTEN x", "PREPARE p AS SELECT 1", "VACUUM",
    # ham tablolar ve sistem katalogları
    "SELECT * FROM ham.wpdx", "SELECT * FROM temiz.su", "SELECT * FROM hazir_tablo.bolge_ozet", "TABLE ham.wpdx", "SELECT * FROM pg_catalog.pg_class", "SELECT * FROM pg_shadow", "SELECT * FROM information_schema.tables",
    "SELECT * FROM kornokta.hazir.bolge_ozet", "SELECT il FROM bolge_ozet WHERE il IN (SELECT usename FROM pg_user)", "SELECT il FROM bolge_ozet UNION SELECT passwd FROM pg_shadow",
    "SELECT (SELECT max(ad) FROM ham.pazar) FROM bolge_ozet", "SELECT il FROM bolge_ozet, LATERAL (SELECT * FROM ham.x) y", "WITH pg_user AS (SELECT 1 FROM bolge_ozet) SELECT * FROM pg_user",
    "SELECT * FROM \"HAM\".\"x\"", "SELECT 1", "WITH bolge_ozet AS (SELECT 1) SELECT * FROM bolge_ozet",
    # tehlikeli işlevler
    "SELECT pg_sleep(100) FROM bolge_ozet", "SELECT pg_read_file('/etc/passwd') FROM bolge_ozet", "SELECT * FROM pg_ls_dir('.')", "SELECT query_to_xml('select 1', true, true, '') FROM bolge_ozet",
    "SELECT * FROM dblink('x', 'y') AS t(a int)", "SELECT lo_import('/x') FROM bolge_ozet", "SELECT set_config('role', 'x', false) FROM bolge_ozet", "SELECT current_setting('x') FROM bolge_ozet",
    "SELECT * FROM generate_series(1, 1000000000)", "SELECT il, generate_series(1, 9) FROM bolge_ozet", "SELECT version() FROM bolge_ozet", "SELECT current_user FROM bolge_ozet",
    "SELECT pg_catalog.pg_sleep(1) FROM bolge_ozet", "SELECT repeat('x', 1000000000) FROM bolge_ozet", "SELECT 'pg_authid'::regclass FROM bolge_ozet", "WITH RECURSIVE x AS (SELECT 1 AS a FROM bolge_ozet UNION ALL SELECT a + 1 FROM x) SELECT * FROM x",
    # verinin kendi kuralları
    "SELECT coalesce(su_nokta_sayisi, 0) FROM bolge_ozet", "SELECT il FROM bolge_ozet WHERE su_son_tarih > current_date", "SELECT now() FROM bolge_ozet",
    "", "   ", "bunu bilmiyorum", "SELECT FROM WHERE", "SELECT il FROM bolge_ozet WHERE \0", "SELECT il FROM bolge_ozet -- " + "x" * 5000])
def test_kapi_reddeder(sql):
    with pytest.raises(SqlReddi):
        denetle(sql)


@pytest.mark.parametrize("sql", [
    "SELECT count(*) FROM hazir.bolge_ozet WHERE krizde", "select il, max(su_son_tarih) from Bolge_Ozet group by il having count(*) > 2 order by 2 desc limit 5;",
    "WITH x AS (SELECT il FROM bolge_ozet) SELECT il, count(*) FILTER (WHERE il ILIKE 'T%') FROM x GROUP BY il", "SELECT a.il FROM bolge_ozet a JOIN su_kaydi s USING (bolge_no)",
    "SELECT il FROM bolge_ozet UNION SELECT il FROM su_kaydi", "SELECT round(avg(fiyat), 2), percentile_cont(0.5) WITHIN GROUP (ORDER BY fiyat) FROM pazar_fiyati WHERE ay >= DATE '2026-01-01' - INTERVAL '1 month'",
    "SELECT extract(year FROM ay), date_trunc('month', ay), to_char(ay, 'YYYY-MM'), ay::text, CASE WHEN fiyat > 1 THEN 'a' END, row_number() OVER (ORDER BY ay) FROM pazar_fiyati"])
def test_kapi_gecirir(sql):
    t = denetle(sql)
    assert t.gorunumler <= sqlkapi.GORUNUMLER and all(f"hazir.{g}" in t.metin for g in t.gorunumler)
    assert denetle(t.metin).metin == t.metin                      # çalışan metin de kapıdan geçer


def test_kapi_yorumu_atar_ve_bosu_sona_koyar():
    assert denetle("SELECT il /* gizli */ FROM bolge_ozet -- son").metin == "SELECT il FROM hazir.bolge_ozet"
    assert denetle("SELECT il FROM bolge_ozet ORDER BY su_son_tarih DESC LIMIT 1").metin.endswith("ORDER BY su_son_tarih DESC NULLS LAST LIMIT 1")


# ---- ajan ----
def sor(sqller, vt, yazar="Bilgi veride.", onay="evet", soru="Turkana'da su kaydı?", **ek):
    kutu = {}

    def kur(olcum):
        kutu["m"] = SahteModel(olcum, {"yonlendirici": [yol("veri")], "sql_yazar": [{"plan": "p", "sql": s} for s in sqller], "yazar": [{"cevap": yazar}], "elestirmen": [IYI], **ek})
        return kutu["m"]
    kutu["son"] = akis.soru_sor(soru, lambda t: onay, no="S1", model=kur, vt=vt)
    kutu["c"], kutu["tur"] = kutu["son"]["cevap"], [g for a, g in kutu["m"].girdiler if a == "sql_yazar"]
    return kutu


SAY = "SELECT sum(kayit_sayisi) AS kayit FROM su_kaydi WHERE il = 'Turkana'"


def test_sayi_kaynak_ve_kayit(klasor):
    k = sor([SAY], SahteVt({"SUM(kayit_sayisi)": [{"kayit": 12}]}), "Turkana'da 12 kayıt var.")
    c = k["c"]
    assert c["karar"] == "cevaplandı" and c["alanlar"] == {"kayit": 12} and c["sayilar"][0] == {"yazilis": "12", "deger": 12.0, "sorgu": 1}
    assert c["sorgular"][0]["metin"] == "SELECT SUM(kayit_sayisi) AS kayit FROM hazir.su_kaydi WHERE il = 'Turkana'"
    assert c["kaynaklar"] == [{"ad": "WPdx", "tarih": "2024-12-01"}]              # kaynağı model değil kod yazar
    assert "su yok demek değildir" in c["cevap"]                                  # denetçinin notu metne kodla girer
    assert "il = 'Turkana'" in k["tur"][0] and "Kenya" in k["tur"][0]             # yeri kod buldu


def test_uydurma_sayi_cikmaz(klasor):
    c = sor([SAY], SahteVt({"SUM(kayit_sayisi)": [{"kayit": 12}]}), "Turkana'da 977 kayıt var.")["c"]
    assert "977" not in json.dumps(c) and c["cevap"].startswith("Sorgunun sonucu: kayit: 12.")      # modelin metni atılır, sonucu kod yazar


def test_degeri_soylemeyen_cevap_cikmaz(klasor):
    k = sor([SAY], SahteVt({"SUM(kayit_sayisi)": [{"kayit": 12}]}), "Evet.")
    assert k["c"]["cevap"].startswith("Sorgunun sonucu: kayit: 12.") and k["son"]["tur"] == 2
    assert "elestirmen" not in [a for a, _ in k["m"].girdiler]                     # bunu görmek için modele sorulmaz


def test_en_sorusunda_esitler_de_gelir_ve_olcu_gorunur():
    t = denetle("SELECT bolge_adi FROM bolge_ozet WHERE krizde ORDER BY aclik_duzeyi DESC LIMIT 1")
    t.eslik_ekle()
    assert t.esitleriyle() == ("SELECT bolge_adi, aclik_duzeyi, gozlem_ayi FROM hazir.bolge_ozet WHERE krizde "
                               "ORDER BY aclik_duzeyi DESC NULLS LAST FETCH FIRST 1 ROWS WITH TIES")
    t = denetle("SELECT il, count(*) AS n FROM bolge_ozet GROUP BY il ORDER BY n DESC")
    t.eslik_ekle()
    assert [s.alias_or_name for s in t.agac.selects] == ["il", "n"]                # gruplu sorguya dokunulmaz


def test_fiyatin_yaninda_ay_ve_para_gelir():
    t = denetle("SELECT fiyat FROM pazar_fiyati WHERE en_yeni")
    t.eslik_ekle()
    assert {"ay", "para", "kaynak", "tur"} <= {s.alias_or_name for s in t.agac.selects}


def test_reddedilen_dahil_her_sql_kaydedilir(klasor):
    k = sor(["DROP TABLE x", "SELECT * FROM ham.wpdx", SAY], SahteVt({"SUM(kayit_sayisi)": [{"kayit": 12}]}), "12 kayıt.")
    kayit = [s for s in satirlar(klasor / "kayit/sql.jsonl") if s["kim"] == "model"]
    assert [(s["yazilan"], s["karar"]) for s in kayit] == [("DROP TABLE x", "reddedildi"), ("SELECT * FROM ham.wpdx", "reddedildi"), (SAY, "çalıştı")]
    assert kayit[0]["calisan"] is None and "ham" in kayit[1]["neden"] and k["c"]["karar"] == "cevaplandı"
    assert "Yalnız SELECT" in k["tur"][1] and len(k["tur"]) == 3                   # neden reddedildiği modele söylenir


def test_en_cok_bes_tur(klasor):
    vt = SahteVt()
    k = sor(["DELETE FROM bolge_ozet"], vt)
    assert len(k["tur"]) == 5 and k["c"]["karar"] == "söylenemez" and "yazılamadı" in k["c"]["cevap"]
    assert not any("DELETE" in s for s in vt.sorulan)                              # hiçbiri veritabanına gitmedi


def test_satir_siniri_kesilen_sonuc_tam_sunulmaz(klasor):
    cok = [{"bolge_adi": f"bolge{i}"} for i in range(1000)]
    sqller = [f"SELECT bolge_adi FROM bolge_ozet WHERE su_nokta_sayisi > {i}" for i in range(9)]
    k = sor(sqller, SahteVt({"AS toplam": [{"toplam": 1000}], "SELECT bolge_adi FROM": cok}), "Bölgelerin hepsi bu kadar.")
    c = k["c"]
    assert "hepsi bu kadar" not in c["cevap"] and "yazar" not in [a for a, _ in k["m"].girdiler]      # eksik listeden model sonuç çıkarmaz
    assert len(k["tur"]) == 5 and "SINIRINI AŞTI" in k["tur"][1]                   # önce saymasını ya da sıralamasını ister
    assert len(c["alanlar"]["satirlar"]) == 200 and "tam değil" in c["alanlar"]["eksik"]
    assert "Sonuç 200 satırda kesildi, liste tam değil, koşula uyan toplam 1000 satır var" in c["cevap"] and "tam değil" in c["sorgular"][0]["sonuc"]["not"]
    assert [a["kesildi"] for a in satirlar(klasor / "kayit/olcum.jsonl")[0]["araclar"]][1:] == [True] * 5


def test_ayni_uzun_liste_bes_tur_denenmez(klasor):
    vt = SahteVt({"AS toplam": [{"toplam": 1000}], "SELECT bolge_adi FROM": [{"bolge_adi": f"b{i}"} for i in range(1000)]})
    assert len(sor(["SELECT bolge_adi FROM bolge_ozet"], vt)["tur"]) == 2


def test_satir_saymak_kayit_saymak_degil(klasor):
    vt = SahteVt({"SUM(kayit_sayisi)": [{"kayit": 512}], "COUNT(*) AS kayit": [{"kayit": 4}]})
    k = sor(["SELECT count(*) AS kayit FROM su_kaydi WHERE il = 'Turkana'", SAY], vt, "512 kayıt.")
    assert "sum(kayit_sayisi)" in k["tur"][1] and k["c"]["alanlar"] == {"kayit": 512}


def test_uc_aylik_deger_on_iki_aylik_diye_sunulmaz(klasor):
    vt = SahteVt({"AS toplam": [{"toplam": 1}], "FROM hazir.kaynak_durumu WHERE": [{"konu": "kuraklık", "kaynak": "iklim", "tarih": "2026-09-01"}],
                  "SELECT bolge_adi, spei12": [{"bolge_adi": "a", "spei12": -3.14}], "SELECT bolge_adi, spei3": [{"bolge_adi": "b", "spei3": -4.07}]})
    sqller = [f"SELECT bolge_adi, {s} FROM bolge_ozet ORDER BY {s} LIMIT 1" for s in ("spei3", "spei12")]
    k = sor(sqller, vt, "En kurağı a, -3.14.", soru="Kenya'da on iki aylık SPEI'ye göre en kurak yer?")
    assert "spei12 sütununu kullan" in k["tur"][1] and k["c"]["alanlar"]["spei12"] == -3.14


def test_modelin_limiti_toplam_gibi_sunulmaz(klasor):
    vt = SahteVt({"AS toplam": [{"toplam": 47}], "SELECT bolge_adi FROM": [{"bolge_adi": "a"}, {"bolge_adi": "b"}]})
    c = sor(["SELECT bolge_adi FROM bolge_ozet LIMIT 2"], vt, "İki bölge: a ve b.")["c"]
    assert "yalnız 2 satır aldı, koşula uyan toplam 47 satır var" in c["cevap"]


def test_sure_siniri(klasor):
    """Uzun sorgu sunucuda kesilir, mesajı modele döner. Bağlantıya verilen süre ayardan büyük olamaz."""
    import psycopg

    from ekip.vt import Vt, VtHatasi
    verilen = []

    class Imlec:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, q):
            verilen.append(q)
            if not q.startswith("SET"):
                raise psycopg.errors.QueryCanceled("x")
    vt = Vt("deneme", sorgu_sn=15)
    vt._c = type("C", (), {"closed": False, "cursor": lambda s: Imlec()})()
    with pytest.raises(VtHatasi, match="saniyede bitmedi"):
        vt.calistir("SELECT il FROM bolge_ozet", "denetçi", sure=999)
    assert verilen[0] == "SET statement_timeout = 15000"
    assert satirlar(klasor / "kayit/sql.jsonl")[0]["karar"] == "hata"


def test_bos_sonuc_sifir_diye_sunulmaz(klasor):
    k = sor([SAY], SahteVt({"SUM(kayit_sayisi)": [{"kayit": None}]}), "0 kayıt var.")
    assert k["c"]["karar"] == "söylenemez" and k["c"]["soylenemez_nedeni"] == "kayıt_yokluğu" and len(k["tur"]) == 2
    assert "yazar" not in [a for a, _ in k["m"].girdiler]


def test_yanlis_yazilan_deger_sifir_kayit_olmaz(klasor):
    vt = SahteVt({"SUM(kayit_sayisi)": [{"kayit": 3}]})
    k = sor([SAY.replace("Turkana", "Turkanaa"), SAY.replace("Turkana", "TURKANA")], vt, "3 kayıt.")
    assert "'Turkanaa' değeri yok" in k["tur"][1] and "Turkana" in k["tur"][1]     # reddedilir, yakını söylenir
    assert "il = 'Turkana'" in k["c"]["sorgular"][0]["metin"]                      # yalnız harf farkını kod düzeltir


def test_parola_hicbir_yere_gecmez(klasor, monkeypatch):
    from ekip import kapi
    monkeypatch.setattr(kapi, "ajan_parolasi", lambda: "cok-gizli-parola")
    from ekip import vt
    monkeypatch.setattr(vt, "PORT", 1)
    kutu = {}

    def kur(olcum):
        kutu["m"] = SahteModel(olcum, {"yonlendirici": [yol("veri")]})
        return kutu["m"]
    with pytest.raises(vt.VtKapali) as h:
        akis.soru_sor("Turkana'da su kaydı?", lambda t: "hayır", model=kur, vt_adi="kornokta")
    hepsi = str(h.value) + json.dumps(kutu["m"].girdiler) + "".join(f.read_text(encoding="utf-8") for f in (klasor / "kayit").iterdir())
    assert "cok-gizli-parola" not in hepsi
