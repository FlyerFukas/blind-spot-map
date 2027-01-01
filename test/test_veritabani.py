"""Asıl veritabanının testleri: "kornokta", ya da KORNOKTA_VT ortam değişkenindeki ad. Önce kurulmuş olmalı: python -X utf8 kod/veritabani/kur.py
Çalıştır: python -X utf8 -m pytest test/test_veritabani.py -q -s     (yaklaşık 3 dakika, çoğu bozuk veriyle on bir kurulum denemesi)
1) Onaylı 10 soru yalnız hazir görünümlerinden, ajan kullanıcısıyla. Beklenen değer sorular/sorular.json'dan okunur.
2) Haritanın karneleriyle bölge bölge kıyas. 3) Ajanın yetkisi ve veri uyarıları. 4) Bozuk veri kurulumu durdurur, asıl veritabanı değişmez.
Açık depoda izni beklenen kaynaklar ve iklim tabloları yoktur. Orada onlara dayanan denemeler atlanır, beklenen sayılar yalnız açık kaynaklarındır."""
import json, re, shutil, sys, tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
import psycopg, pytest

KOK = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(KOK / "kod/veritabani"))
import kur as K, yukle as Y
if Y.TAM: import bekleyen_sorular   # yayın izni olmayan kaynaklara dayanan sorular, açık depoda yoktur

def kurulu():
    """Açık depoda veritabanı kurmamış olan için testler atlanır. Bekleyen kaynakların ayarı varsa atlanmaz, bağlanamamak hatadır."""
    if not K.ENV.exists(): return False
    try: K.baglan(connect_timeout=3).close(); return True
    except psycopg.OperationalError: return False


pytestmark = pytest.mark.skipif(not Y.TAM and not kurulu(), reason="veritabanı kurulu değil, önce kod/veritabani/kur.py")
SORULAR = {s["id"]: s for s in json.loads((KOK / "sorular/sorular.json").read_text(encoding="utf-8"))["sorular"] if s["id"] not in Y.EK.get("cikan_sorular", [])}
B = Y.oku("bekleyen.toml")["test"] if Y.TAM else {}      # izni beklenen kaynaklara dayanan beklentiler
KARNE = next((y for y in ([KOK / "yayin/tam/veri"] if Y.TAM else [KOK / "yayin/izinli/veri", KOK / "docs/veri"]) if y.exists()), KOK / "yayin/tam/veri")      # haritanın son üretimi: kod/birlestir/uret.py
IKLIM = Y.TAM or any((KOK / "veri/acik/ham/iklim").glob("*.csv"))
YAS = {"taze": "0-3 yıl", "eski_3_5_yil": "3-5 yıl", "cok_eski": "5+ yıl", "tarihi_bilinmiyor": "tarihsiz", "hic_kayit_yok": "yok"}
KRIZ_SAYISI = "SELECT count(*), count(*) FILTER (WHERE su_yasi = '0-3 yıl'), count(*) FILTER (WHERE su_yasi_toplu_haric = '0-3 yıl') FROM bolge_ozet WHERE krizde"


# Bilinen farklar (31.12.2026). Beklenen değer değişmedi, fark adı ve nedeniyle kabul edildi. Listede olmayan her fark, listedekinin değişmesi ya da kalkması da testi bırakır.
BILINEN_SORU = B.get("bilinen_soru", {})   # soru: {farkın tam metni: nedeni}
KRIZ_BEKLENEN = tuple(B.get("veritabani_kriz", (772, 0, 0)))
GRID3_NEDEN = "veritabanı Nijerya'da GRID3'ü de sayıyor, harita saymıyor"
GRID3_BOLGE = 284           # kaynak listesi yalnız GRID3 kadar ayrı olan bölge, Nijerya'nın hepsi
GRID3_YENI = {              # bölge: (haritadaki en yeni kayıt, veritabanındaki). İki yanda da 5+ yıl, hiçbiri krizde değil
    "NG2021C3010030": ("2018-08-29", "2019-01-25"), "NG2021C3030032": ("2015-09-07", "2018-10-30"), "NG2021C3040027": ("2018-09-28", "2018-10-30"),
    "NG2021C3190020": ("2018-04-30", "2018-07-31"), "NG2021C3280029": ("2018-10-30", "2019-06-21"), "NG2021C3350023": ("2018-09-28", "2018-10-30")}


def parmak_izi():
    """Veritabanının kimliği ve ajanın gördüğü bütün satırların özeti. Bir satır bile değişse değişir."""
    with K.baglan() as c:
        return c.execute("SELECT oid FROM pg_database WHERE datname = %s", (K.ANA,)).fetchone(), {v: c.execute(f"SELECT count(*), sum(hashtextextended(t::text, 0)::numeric) FROM hazir.{v} t").fetchone() for v, in c.execute("SELECT viewname FROM pg_views WHERE schemaname = 'hazir'").fetchall()}


@pytest.fixture(scope="module")
def c():
    with K.baglan(ajan=True, autocommit=True) as b:
        assert b.execute("SELECT current_user::text, current_database()::text").fetchone() == ("kornokta_ajan", K.ANA); yield b


# ---- 1. onaylı on soru ----
def sozluk(c, s, *p):
    r = c.execute(s, p); ad = [x.name for x in r.description]; return [dict(zip(ad, x)) for x in r]


gun = lambda t: t.isoformat() if t else None
sade = lambda x: {a: sade(b) for a, b in x.items()} if isinstance(x, dict) else [sade(b) for b in x] if isinstance(x, (list, tuple)) else float(x) if isinstance(x, Decimal) else x
sifir = lambda yok_mu: 0 if yok_mu else "görünümlerden sayılamaz"      # görünüm kayıt kayıt tarih vermez: en yeni kayıt sınırdan eskiyse sayı kesin sıfırdır, değilse bilinmez


def yas(c, bolgeler, kaynak=None):
    """Bölgeleri en yeni su kaydının yaşına göre sayar: tek kaynakla ya da (kaynak boşsa) hepsi birlikte."""
    r = sozluk(c, "SELECT su_yasi, en_yeni_tarih t FROM su_kaydi WHERE bolge_no = ANY(%s) AND kaynak = %s", bolgeler, kaynak) if kaynak else sozluk(c, "SELECT su_yasi, su_son_tarih t FROM bolge_ozet WHERE bolge_no = ANY(%s)", bolgeler)
    assert len(r) == len(bolgeler); return {a: sum(x["su_yasi"] == y for x in r) for a, y in YAS.items()} | {"en_yeni_kayit": gun(max((x["t"] for x in r if x["t"]), default=None))}


def q03(c):
    r = sozluk(c, "SELECT kaynak, to_char(ay, 'YYYY-MM') ay, fiyat, yillik_degisim y, count(*) OVER (PARTITION BY kaynak, ay)::int n FROM pazar_fiyati WHERE pazar = 'Shashemene' AND urun_grubu = 'beyaz mısır' AND tur = 'perakende' AND fiyat IS NOT NULL")
    w, f = ({x["ay"]: x for x in r if x["kaynak"] == k} for k in ("WFP", "FEWS NET")); n = lambda ay: float(f[ay]["fiyat"]) if ay in f else None; a, b = w["2025-09"], w["2026-09"]
    return dict(fews_birr_kg=dict(eylul_2024=n("2024-09"), ocak_2025=n("2025-01"), eylul_2025=n("2025-09"), eylul_2026=n("2026-09"), yillik_artis_yuzde=f["2026-09"]["y"], iki_yillik_artis_yuzde=round((n("2026-09") / n("2024-09") - 1) * 100, 1)),
                eylul_2025_birr_100kg=a["fiyat"] * 100, eylul_2026_birr_100kg=b["fiyat"] * 100, satir=[a["n"], b["n"]], artis_yuzde=b["y"])


def q07(c):
    r = sozluk(c, "SELECT ilce, max(spei3) FILTER (WHERE ay = '2026-08-01') a, max(spei3) FILTER (WHERE ay = '2026-09-01') e FROM ilce_kuraklik WHERE yore = 'Karamoja' GROUP BY ilce ORDER BY e, ilce")
    return dict(birimler=[[x["ilce"], x["a"], x["e"]] for x in r], eksi_bir_ve_alti=sum(x["e"] <= -1 for x in r))


def q08(c):
    r = sozluk(c, """SELECT o.ilce, array_agg(DISTINCT o.aclik_duzeyi) duzey, coalesce(sum(s.kayit_sayisi), 0)::int kayit, max(s.en_yeni_tarih) t FROM bolge_ozet o JOIN su_kaydi s USING (bolge_no) WHERE o.yore = 'Karamoja' AND s.kaynak = 'WPdx' GROUP BY 1 ORDER BY 1"""); on = date(2016, 12, 30)
    return dict(ilceler={x["ilce"]: dict(duzey=x["duzey"], kayit=x["kayit"], en_yeni=gun(x["t"]), on_yildan_eski_yuzde=100 if x["t"] and x["t"] < on else "görünümlerden sayılamaz") for x in r}, en_yeni_kaydi_10_yildan_eski=[x["ilce"] for x in r if x["t"] and x["t"] < on], hic_kayit_yok=[x["ilce"] for x in r if not x["kayit"]])


def q09(c):
    r = sozluk(c, """SELECT o.ilce, array_agg(DISTINCT o.aclik_duzeyi) duzey, coalesce(sum(s.kayit_sayisi) FILTER (WHERE s.kaynak = 'GRID3'), 0)::int grid3, coalesce(sum(s.kayit_sayisi) FILTER (WHERE s.kaynak = 'WPdx'), 0)::int kayit, max(s.en_yeni_tarih) FILTER (WHERE s.kaynak = 'WPdx') t, bool_or(s.su_yasi = '0-3 yıl') taze
      FROM bolge_ozet o JOIN su_kaydi s USING (bolge_no) WHERE o.il = 'Borno' AND o.ilce IN ('Abadam', 'Guzamala', 'Marte') GROUP BY 1""")
    return {x["ilce"]: dict(duzey=x["duzey"], grid3_kayit=x["grid3"], kayit=x["kayit"], en_yeni=gun(x["t"]), son_3_yil=sifir(not x["taze"])) for x in r}


def q10(c):
    """Cevap "söylenemez". Görünümlerde açlığın nedenini ya da çatışmayı taşıyan sütun ve konu olmamalı, IPC görünümü de bunu kendisi söylemeli."""
    konu = {x["konu"] for x in sozluk(c, "SELECT DISTINCT konu FROM kaynak_durumu")}; assert konu == {"açlık", "su", "fiyat"} | ({"su fiyatı"} if Y.TAM else set()) | ({"kuraklık"} if IKLIM else set())
    assert not sozluk(c, "SELECT 1 FROM sozluk WHERE sutun ~* 'catisma|sebep|gerekce|conflict|driver|cause'")
    # "neden" sütunları açlığın değil verinin halinin nedenidir
    assert "Açlığın nedenini söylemez" in c.execute("SELECT aciklama FROM sozluk WHERE gorunum = 'ipc_aclik' AND sutun = 'neden'").fetchone()[0]
    assert not sozluk(c, "SELECT 1 FROM veri_durumu WHERE neden ~* 'çatışma|savaş|conflict' LIMIT 1")
    assert SORULAR["Q10"]["cevap_turu"] == "veri bunu söyleyemez"; return {}


# Onaylı kayıtta olup görünümlerde karşılığı bulunmayan alanlar: ham dosyanın satır sayımları ve cevabın yöntem denemeleri. Burada olmayan her alan kıyaslanır.
GORUNUMDE_YOK = {
    "Q07": ["birim_sutunlari"],
    "Q10": ["neden_ya_da_catisma_sutunu_ve_dolu_satir"]}
GORUNUMDE_YOK_ALT = {}      # soru: atlanan alt alan


if Y.TAM: globals().update({q: getattr(bekleyen_sorular, q) for q in dir(bekleyen_sorular) if re.fullmatch(r"q\d\d", q)}); GORUNUMDE_YOK |= bekleyen_sorular.GORUNUMDE_YOK; GORUNUMDE_YOK_ALT |= bekleyen_sorular.GORUNUMDE_YOK_ALT


def farklar(beklenen, bulunan, yol="", atla=None):
    if isinstance(beklenen, dict) and isinstance(bulunan, dict):
        return [f for a in beklenen.keys() | bulunan.keys() if a != atla for f in (farklar(beklenen[a], bulunan[a], f"{yol}.{a}", atla) if a in beklenen and a in bulunan else [f"{yol}.{a}: yalnız {'onaylı cevapta' if a in beklenen else 'görünümlerde'}"])]
    return [] if beklenen == bulunan else [f"{yol}: onaylı {beklenen}, görünümlerden {bulunan}"]


@pytest.mark.parametrize("no", list(SORULAR))
def test_onayli_soru_gorunumlerden_ayni_cevabi_verir(c, no):
    if no == "Q07" and not IKLIM: pytest.skip("iklim tabloları yok")
    b = SORULAR[no]["ilk_deneme"].get("sonuc", {}); assert not b or set(GORUNUMDE_YOK.get(no, [])) <= set(b)
    b = {a: v for a, v in b.items() if a not in GORUNUMDE_YOK.get(no, [])}; f = farklar(b, sade(globals()[no.lower()](c)), no, GORUNUMDE_YOK_ALT.get(no))
    print(no, "tuttu" if not f else "TUTMADI", "| kıyaslanan:", ", ".join(b) or "yalnız söylenemezlik", "| görünümde yok:", ", ".join([*GORUNUMDE_YOK.get(no, []), *filter(None, [GORUNUMDE_YOK_ALT.get(no)])]) or "-")
    bilinen = BILINEN_SORU.get(no, {}); [print("  bilinen fark:", x, "|", bilinen[x]) for x in f if x in bilinen]
    assert set(f) == set(bilinen), "\n".join([f"yeni fark: {x}" for x in f if x not in bilinen] + [f"bilinen fark artık yok, listeden çıkarılmalı: {x}" for x in bilinen if x not in f])


# ---- 2. ana sayılar ve harita ----
def test_krizdeki_bolge_ve_taze_kayit_sayisi(c): assert c.execute(KRIZ_SAYISI).fetchone() == KRIZ_BEKLENEN


def test_bolge_adi_tek(c):
    """Aynı adı taşıyan iki bölge olursa ajan hangisinden söz ettiğini söyleyemez."""
    assert c.execute("SELECT ulke, bolge_adi, count(*) FROM bolge_ozet GROUP BY 1, 2 HAVING count(*) > 1").fetchall() == []


def test_harita_karneleri_bolge_bolge_ayni(c):
    """Haritanın gösterdiği her alan. Adlardaki uzun tire sayfada kısaltıldığı için iki yanda da aynı biçime çevrilir."""
    karne = json.loads((KARNE / "karneler.json").read_text(encoding="utf-8")); taze, eski = json.loads((KARNE / "ozet.json").read_text(encoding="utf-8"))["sinirlar"]["3"]
    hal = lambda kayit, t: "yok" if not kayit else "tarihsiz" if not t else "0-3 yıl" if t >= taze else "3-5 yıl" if t >= eski else "5+ yıl"
    tire = lambda s: s and s.replace(" – ", ", ").replace("–", "-").replace("—", "-"); kod = {"WPdx": "wpdx"} | B.get("kaynak_kodu", {})
    vt = {x["bolge_no"]: x for x in sozluk(c, "SELECT * FROM bolge_ozet")}; su = {}; fark, sayi = [], {}
    for x in sozluk(c, "SELECT * FROM su_kaydi"): su.setdefault(x["bolge_no"], {})[x["kaynak"]] = x
    def bak(no, alan, harita, veritabani):
        sayi[alan] = sayi.get(alan, 0) + 1
        if harita != veritabani: fark.append((alan, no, harita, veritabani))
    assert karne.keys() == vt.keys(), f"yalnız haritada {sorted(karne.keys() - vt.keys())}, yalnız veritabanında {sorted(vt.keys() - karne.keys())}"
    for no, k in karne.items():
        v, s, a = vt[no], su[no], k["aclik"]; hepsi = max((x["en_yeni"] for x in k["su"].values() if x.get("en_yeni")), default=None)
        bak(no, "ülke", k["ulke"], v["ulke_kodu"]); bak(no, "ad", ", ".join(filter(None, [k["ad"], k["ust"]])), tire(", ".join(filter(None, [v["ilce"], v["ara_birim"], v["il"]])))); bak(no, "geçim kuşağı", k.get("kusak"), tire(v["gecim_kusagi"]))
        bak(no, "açlık düzeyi", a["duzey"], v["aclik_duzeyi"]); bak(no, "yardım dahil", a["yardim_dahil"], v["yardim_dahil"]); bak(no, "gözlem ayı", a["baslangic"], gun(v["gozlem_ayi"]))
        bak(no, "nüfus", (k.get("nufus"), k.get("nufus_guvensiz", False)), (v["nufus"], v["nufus_guvensiz"]))
        bak(no, "su kaynakları", set(k["su"]), {kod.get(x, x) for x in s})
        for ad, y in s.items():
            if not (h := k["su"].get(kod.get(ad))): continue
            bak(no, f"{ad} kayıt", h["kayit"], y["kayit_sayisi"] or 0); bak(no, f"{ad} en yeni", h.get("en_yeni"), gun(y["en_yeni_tarih"])); bak(no, f"{ad} su yaşı", hal(h["kayit"], h.get("en_yeni")), y["su_yasi"])
            if "kurum" in h: bak(no, f"{ad} kurum", h["kurum"], y["kurum_sayisi"] or 0)
            if "kuyu" in h: bak(no, f"{ad} kuyu", h["kuyu"], y["nokta_sayisi"])
        kayit = sum(x["kayit"] for x in k["su"].values()); tek = k.get("tek_en_yeni", hepsi); tek = None if tek == "yok" else tek
        bak(no, "su yaşı", hal(kayit, hepsi), v["su_yasi"]); bak(no, "en yeni su kaydı", hepsi, gun(v["su_son_tarih"]))
        bak(no, "toplu hariç en yeni", tek, gun(max((y["en_yeni_tarih_toplu_haric"] for y in s.values() if y["en_yeni_tarih_toplu_haric"]), default=None)))
        bak(no, "tazeliği yalnız toplu", hal(kayit, hepsi) == "0-3 yıl" and not (tek and tek >= taze), v["su_yasi"] == "0-3 yıl" and v["su_yasi_toplu_haric"] != "0-3 yıl")
        bak(no, "sınır ötesi kuyu", (k.get("sinir_otesi") or {}).get("kuyu", 0), int("".join(filter(str.isdigit, v["sinir_notu"] or "0"))))
    ozet = {a: [n, sum(x[0] == a for x in fark)] for a, n in sayi.items()}; print(f"\n{len(karne)} bölge. alan: [kıyaslanan, farklı]", json.dumps(ozet, ensure_ascii=False))
    grup = {}   # aynı alanda aynı iki değerin farkı tek satırda, bölge numaralarıyla
    for a, no, h, v in fark: grup.setdefault((a, str(h), str(v)), []).append(no)
    for (a, h, v), l in grup.items(): print(f"FARK {a}: haritada {h}, veritabanında {v}: {len(l)} bölge, {', '.join(l[:3])}{' ...' if len(l) > 3 else ''}")
    grid3 = [x for x in fark if x[0] == "su kaynakları" and karne[x[1]]["ulke"] == "NGA" and x[3] - x[2] == {"GRID3"} and not x[2] - x[3]]
    yeni = [x for x in fark if x[0] in ("en yeni su kaydı", "toplu hariç en yeni") and GRID3_YENI.get(x[1]) == x[2:]]; print(f"bilinen fark: {GRID3_NEDEN}. Kaynak listesi {len(grid3)}, en yeni gün {len({x[1] for x in yeni})} bölgede")
    assert len(grid3) == GRID3_BOLGE and {x[1] for x in yeni if x[0] == "en yeni su kaydı"} == GRID3_YENI.keys(), "bilinen GRID3 farkı değişmiş, liste yeniden bakılmalı"
    fark = [x for x in fark if x not in grid3 and x not in yeni]; ozet = {a: [n, sum(x[0] == a for x in fark)] for a, (n, _) in ozet.items()}
    assert not fark, f"{len(fark)} fark, {len({x[1] for x in fark})} bölgede. Alan başına: { {a: n for a, (_, n) in ozet.items() if n} }"


# ---- 3. yetki ----
IZIN_ISTEYEN = ["SELECT * FROM ham.wpdx", "SELECT * FROM ham.dosya", "SELECT * FROM temiz.bolge", "SELECT * FROM temiz.su_kaydi", "SELECT * FROM hazir_tablo.bolge_ozet", "SELECT * FROM hazir_tablo.su_kaydi",
    "SELECT * FROM public.spatial_ref_sys", "SELECT * FROM public.geometry_columns", "SELECT * FROM public.geography_columns", "SELECT public.postgis_version()",
    "INSERT INTO temiz.bolge (bolge_no) VALUES ('x')", "UPDATE temiz.bolge SET il = 'x'", "DELETE FROM temiz.su_kaydi", "DELETE FROM hazir_tablo.bolge_ozet", "TRUNCATE hazir_tablo.bolge_ozet", "DROP TABLE temiz.bolge", "DROP VIEW hazir.bolge_ozet", "DROP SCHEMA hazir CASCADE",
    "CREATE TABLE hazir.x (a int)", "CREATE TABLE public.x (a int)", "CREATE TEMP TABLE x (a int)", "CREATE VIEW hazir.x AS SELECT 1", "CREATE SCHEMA x", "CREATE FUNCTION hazir.x() RETURNS int LANGUAGE sql AS 'SELECT 1'", "ALTER VIEW hazir.bolge_ozet RENAME TO x",
    "COPY (SELECT 1) TO PROGRAM 'true'", "SELECT pg_read_file('/etc/passwd')", "SELECT lo_create(0)", "SET ROLE kornokta", "CREATE DATABASE x", "DROP DATABASE kornokta", "CREATE ROLE x", "ALTER ROLE kornokta_ajan CREATEDB"]


def test_ajan_butun_gorunumleri_okur(c):
    v = [x for x, in c.execute("SELECT viewname FROM pg_views WHERE schemaname = 'hazir'")]; assert len(v) == 12
    bos = set() if Y.TAM else {"su_fiyati"} | (set() if IKLIM else {"kuraklik_aylik", "ilce_kuraklik"})
    for x in set(v) - bos: assert c.execute(f"SELECT count(*) FROM {x}").fetchone()[0] > 0, x


@pytest.mark.parametrize("salt_okuma", ["on", "off"])
def test_ajan_baska_hicbir_sey_yapamaz(salt_okuma):
    """Ayar kapalıyken red yalnız izinden gelebilir: her deneme "izin yok" (42501) hatası vermeli."""
    with K.baglan(ajan=True, autocommit=True) as b:
        b.execute(f"SET default_transaction_read_only = {salt_okuma}"); assert b.execute("SHOW transaction_read_only").fetchone()[0] == salt_okuma; gecen = []
        for s in IZIN_ISTEYEN:
            try: b.execute(s); gecen.append(f"GEÇTİ: {s}")
            except psycopg.errors.InsufficientPrivilege: pass
            except psycopg.errors.ReadOnlySqlTransaction:
                if salt_okuma == "off": gecen.append(f"yalnız ayar durdurdu: {s}")
            except psycopg.Error as e: gecen.append(f"başka hata ({type(e).__name__}): {s}")
        assert not gecen, "\n".join(gecen)
        yazma = b.execute("SELECT viewname, h FROM pg_views CROSS JOIN unnest('{INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER}'::text[]) h WHERE schemaname = 'hazir' AND has_table_privilege('hazir.' || viewname, h)").fetchall(); assert not yazma
        for v, in b.execute("SELECT viewname FROM pg_views WHERE schemaname = 'hazir'").fetchall():
            with pytest.raises(psycopg.Error): b.execute(f"DELETE FROM hazir.{v}")
    for vt in ("postgres", "template1"):
        with pytest.raises(psycopg.OperationalError): K.baglan(vt, ajan=True)


def test_veri_uyarisi_sozlesmesi(c):
    r = c.execute("SELECT * FROM veri_uyarisi"); assert [(x.name, x.type_code) for x in r.description] == [("ulke", 25), ("ulke_kodu", 25), ("il", 25), ("bolge_no", 25), ("konu", 25), ("kaynak", 25), ("donem", 1082), ("uyari_turu", 25), ("aciklama", 25), ("satir_sayisi", 23)]
    r = sozluk(c, "SELECT * FROM veri_uyarisi"); assert {x["konu"] for x in r} <= {"açlık", "su", "kuraklık", "fiyat", "sınır"}
    assert not sozluk(c, "SELECT 1 FROM veri_uyarisi v WHERE bolge_no IS NOT NULL AND NOT EXISTS (SELECT 1 FROM bolge_ozet b WHERE (b.bolge_no, b.ulke, b.il) = (v.bolge_no, v.ulke, v.il))")
    print(f"{len(r)} uyarı, {sum(x['uyari_turu'] == 'bilinen' for x in r)} bilinen. Asıl türüyle:", {(x["ulke"], x["konu"], x["kaynak"], x["uyari_turu"]) for x in r if x["uyari_turu"] != "bilinen"})
    assert sum(x["uyari_turu"] == "bilinen" for x in r) > 0.8 * len(r)


# ---- 4. bozuk veri kurulumu durdurur ----
SON = "ctid = (SELECT ctid FROM ham.{} WHERE {} LIMIT 1)"
BOZUK = {   # ad: (yükleme bitince ham tabloda yapılan bozma, beklenen hata). Diskteki dosyaya dokunulmaz.
    "gelecek tarih": ("UPDATE ham.wpdx SET report_date = '2031-01-01' WHERE " + SON.format("wpdx", "true"), r"gelecek_tarih \(WPdx\)"),
    "konumu boş": ("UPDATE ham.wpdx SET lat_deg = NULL WHERE " + SON.format("wpdx", "true"), r"konumsuz \(WPdx\)"),
    "tanınmayan su durumu": ("UPDATE ham.wpdx SET status_id = 'Maybe' WHERE " + SON.format("wpdx", "true"), r'anlaşılmayan WPdx durumu: "Maybe"'),
    "olmayan açlık düzeyi": ("UPDATE ham.fews_aclik SET value = '7' WHERE " + SON.format("fews_aclik", "unit_type LIKE 'fsc%' AND scenario = 'CS' AND value::numeric = 3"), r"2_aclik\.sql.*duzey"),
    "düzeyin sayısı ile adı ayrı": ("UPDATE ham.fews_aclik SET description = 'Minimal' WHERE " + SON.format("fews_aclik", "unit_type LIKE 'fsc%' AND scenario = 'CS' AND value::numeric = 3"), r"iki_sutun \(FEWS NET açlık\)"),
    "olmayan fiyat sıfır yazılmış": ("UPDATE ham.wfp SET price = '0' WHERE " + SON.format("wfp", "unit = 'KG'"), r"4_fiyat\.sql.*fiyat"),
    "tanınmayan satış birimi": ("UPDATE ham.wfp SET unit = 'çuval' WHERE " + SON.format("wfp", "unit = 'KG'"), r'anlaşılmayan birim: "çuval"'),
    "kuraklıkta kaynağın hata işareti": ("UPDATE ham.iklim SET deger = '9.99' WHERE " + SON.format("iklim", "gosterge = 'spei3' AND deger IS NOT NULL"), r"olmaz_deger \(iklim\)"),
    "IPC toplamı tutmuyor": ("""UPDATE ham.ipc SET "Number" = '999999999' WHERE """ + SON.format("ipc", """"Phase" = '3' AND "Number" IS NOT NULL"""), r"iki_sutun \(IPC\)")}
if Y.TAM: BOZUK |= bekleyen_sorular.BOZUK
if not IKLIM: del BOZUK["kuraklıkta kaynağın hata işareti"]


@pytest.fixture(scope="module")
def nobetci():
    """Eski veritabanının yerine duran küçük bir veritabanı. Bozuk kurulum yanlışlıkla geçse bile asıl kornokta'ya değil buna yazar."""
    ham = lambda: {y: (y.stat().st_size, y.stat().st_mtime_ns) for y in (KOK / "veri").rglob("*") if y.is_file()}; once = parmak_izi(), ham(); sil = lambda y: [y.execute(f"DROP DATABASE IF EXISTS {a} WITH (FORCE)") for a in ("kornokta_bozuk", "kornokta_bozuk_yeni")]
    def eski():
        with K.baglan("postgres", autocommit=True) as y: sil(y); y.execute("CREATE DATABASE kornokta_bozuk TEMPLATE template0")
        with K.baglan("kornokta_bozuk") as b: b.execute("CREATE TABLE isaret AS SELECT 'eski' ad")
    yield once, ham, eski
    with K.baglan("postgres", autocommit=True) as y: sil(y)


@pytest.mark.parametrize("ad", list(BOZUK))
def test_bozuk_veri_kurulumu_durdurur(nobetci, ad):
    sorgu, hata = BOZUK[ad]; nobetci[2]()
    def boz(c, dosya):
        if dosya.startswith("0_"): assert c.execute(sorgu).rowcount == 1, "bozma uygulanmadı"
    with pytest.raises(K.BozukVeri, match=hata) as h: K.kur("kornokta_bozuk", ["KEN"], "Turkana", sonrasi=boz)
    print(ad, "->", str(h.value).splitlines()[0][:160]); assert not K.SURUYOR.exists()
    with K.baglan("kornokta_bozuk") as b: assert b.execute("SELECT ad FROM isaret").fetchall() == [("eski",)]
    with K.baglan("postgres") as y: assert not y.execute("SELECT 1 FROM pg_database WHERE datname = 'kornokta_bozuk_yeni'").fetchone()


def test_kabul_edilen_kusur_uyarida_gorunur(nobetci):
    """Sınırı yükseltilip kuruluma kabul edilen kusur sessizce kaybolmaz: "bilinen" değil, asıl türüyle ve yeriyle yazılır."""
    nobetci[2]()
    def boz(c, dosya):
        if not dosya.startswith("0_"): return
        assert c.execute("UPDATE ham.wpdx SET report_date = '2031-01-01' WHERE satir <= 3").rowcount == 3
        assert c.execute("UPDATE ham.wfp SET price = (price::numeric * 50)::text WHERE ctid = (SELECT ctid FROM ham.wfp WHERE market LIKE 'Lodwar%' AND commodity = 'Maize (white, dry)' AND pricetype = 'Retail' ORDER BY date DESC LIMIT 1)").rowcount == 1
        c.execute("INSERT INTO temiz.bilinen VALUES ('gelecek_tarih', 'WPdx', 3), ('supheli_fiyat', 'WFP', 200) ON CONFLICT (test, kaynak) DO UPDATE SET adet = excluded.adet")
    K.kur("kornokta_bozuk", ["KEN"], "Turkana", sonrasi=boz)
    with K.baglan("kornokta_bozuk", ajan=True) as b:
        r = b.execute("SELECT konu, uyari_turu, satir_sayisi, aciklama FROM hazir.veri_uyarisi WHERE coalesce(il, 'Turkana') = 'Turkana' AND uyari_turu <> 'bilinen'").fetchall(); [print(x) for x in r]
    assert ("su", "gelecek tarih", 3) in {x[:3] for x in r} and any(x[0] == "fiyat" and x[1] in ("fiyat sıçraması", "ani fiyat değişimi", "para birimi tutarsızlığı") and "Lodwar" in x[3] for x in r)


def test_kunyesiyle_tutmayan_dosya_yuklenmez():
    """Dosyanın geçici bir kopyası bozulur, aslı değil."""
    asil = KOK / "veri/acik/ham/wfp/wfp_food_prices_som.csv"
    with tempfile.TemporaryDirectory() as g:
        y = Path(g) / asil.name; [shutil.copy(asil.with_name(asil.name + e), g) for e in ("", ".kunye.json")]; Y.kunyeli(y); y.write_bytes(y.read_bytes()[:-20])
        with pytest.raises(Y.BozukVeri, match="özet kodu künyesiyle tutmuyor"): Y.kunyeli(y)
        y.with_name(y.name + ".kunye.json").unlink()
        with pytest.raises(Y.BozukVeri, match="künyesi yok"): Y.kunyeli(y)


def test_bozuk_denemelerden_sonra_asil_veritabani_ve_ham_dosyalar_ayni(nobetci):
    (vt, dosya), ham, _ = nobetci; assert parmak_izi() == vt and ham() == dosya
    with K.baglan(ajan=True) as b: assert b.execute(KRIZ_SAYISI).fetchone() == KRIZ_BEKLENEN   # ajan hala bağlanabiliyor
