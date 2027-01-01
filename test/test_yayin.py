"""Yayın sürümleri (kart 4.1). Önce üretilmiş olmalı: python -X utf8 kod/birlestir/uret.py
1) izinli sürüm, izni belirsiz dosyalar hiç yokken de bayt bayt aynı üretiliyor, yani içinde onlardan gelen bir şey olamaz.
2) Sayfanın sayımı (harita/hesap.js) indirilen tablodan ayrıca yapılan sayımla her tazelik sınırında tutuyor.
Açık depoda yalnız izinli sürüm vardır (docs/). Orada tam sürümü ya da ham veriyi isteyen testler atlanır, ötekiler docs/ üstünde çalışır."""
import csv, io, json, re, shutil, subprocess, sys, tempfile, tomllib
from collections import Counter
from pathlib import Path
import pytest

KOK = Path(__file__).resolve().parents[1]; TAM, IZINLI = KOK / "yayin/tam", KOK / "yayin/izinli"
if not IZINLI.exists(): IZINLI = KOK / "docs"
BEKLEYEN = KOK / "ayar/bekleyen.toml"; B = tomllib.loads(BEKLEYEN.read_text(encoding="utf-8"))["test"] if BEKLEYEN.exists() else None   # izni netleşmemiş sayılar, açık depoda yok
AD = re.compile(B["ad_kalibi"] if B else "izin_bekleyen", re.I)
pytestmark = pytest.mark.skipif(not IZINLI.exists(), reason="önce kod/birlestir/uret.py")
tam_ister = pytest.mark.skipif(not (TAM.exists() and B), reason="tam sürüm yok (açık depoda olmaz)")
ham_ister = pytest.mark.skipif(not all((KOK / y).exists() for y in ("veri/fews/ham/fews_aclik_KEN.geojson", "veri/acik/ham/wpdx/wpdx_KEN.csv")), reason="ham veri yok, önce kod/indir/indir.py wpdx fews_aclik")
j = lambda y: json.loads(y.read_text(encoding="utf-8"))
dosya = lambda kok: {y.relative_to(kok).as_posix(): y for y in kok.rglob("*") if y.is_file()}
tablo = lambda y: list(csv.DictReader(io.StringIO(y.read_text(encoding="utf-8-sig"))))


@pytest.fixture
def gecici():
    with tempfile.TemporaryDirectory() as y: yield Path(y)


@ham_ister
def test_izinli_surum_izni_belirsiz_dosyalar_olmadan_ayni_uretilir(gecici):
    """Klasör yolu boş yere çevrilir: kod onlardan birini açsa hata verir, içeriğinden bir şey kullansa çıktı değişir."""
    kod = f"""import sys, pathlib; sys.path.insert(0, r'{KOK / "kod/birlestir"}')
import kaynaklar as K, uret
yok = pathlib.Path(r'{gecici / "yok"}'); K.BEKLEYEN = yok
K.SU = {{k: ({{u: yok / y.name for u, y in d.items()}} if k != 'wpdx' else d) for k, d in K.SU.items()}}
K.YAYIN = pathlib.Path(r'{gecici / "yayin"}')
uret.yaz = lambda s, d: [((K.YAYIN / s / a).parent.mkdir(parents=True, exist_ok=True), (K.YAYIN / s / a).write_bytes(b)) for a, b in d.items()]
uret.uret(['izinli'])"""
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", kod], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8"); assert r.returncode == 0, r.stderr[-2000:]
    a, b = dosya(gecici / "yayin/izinli"), dosya(IZINLI)
    assert a.keys() == b.keys() and [x for x in a if a[x].read_bytes() != b[x].read_bytes()] == []


def test_izinli_surumde_ad_ve_alan_kalmadi():
    for ad, y in dosya(IZINLI).items():
        if not ad.startswith("kutuphane/"): assert not AD.search(y.read_bytes().decode("utf-8", "ignore")), ad
    assert {frozenset(k["su"]) for k in j(IZINLI / "veri/karneler.json").values()} == {frozenset(["wpdx"])}
    assert all(set(k) <= {"ulke", "ad", "ust", "kusak", "aclik", "su", "nufus", "nufus_guvensiz", "kurak"} for k in j(IZINLI / "veri/karneler.json").values())
    assert {frozenset(f["properties"]) for f in j(IZINLI / "veri/bolgeler.json")["features"]} == {frozenset("no u d w".split())}
    assert {k for u in j(IZINLI / "veri/ozet.json")["kaynak_en_yeni"].values() for k in u} == {"wpdx"}
    if TAM.exists(): assert set(dosya(TAM)) - set(dosya(IZINLI)) == {"indir/other-water-sources-permission-pending.csv"}


def test_izinli_surumde_belirsiz_kaynaga_dayanan_soru_ve_toplam_yok():
    sorular = j(KOK / "sorular/sorular.json")["sorular"]; cikan = tomllib.loads((KOK / "ayar/yayin.toml").read_text(encoding="utf-8"))["cikan_sorular"]
    for yol in ("index.html", "en/index.html"):
        s = (IZINLI / yol).read_text(encoding="utf-8")
        for q in sorular: assert (f'id="{q["id"].lower()}"' in s) != (q["id"] in cikan or any("izin_bekleyen" in v["dosya"] for v in q["veri"])), q["id"]
        if B: assert not re.search(B["yasak_sayi"], s)


def test_ana_tablo_ve_sinir_dosyasi_ayni_bolgeleri_tasir():
    t = tablo(IZINLI / "indir/blind-spot-regions.csv"); g = j(IZINLI / "indir/blind-spot-regions.geojson")["features"]
    assert len({s["area_id"] for s in t}) == len(t) == 2589 and [s["area_id"] for s in t] == [f["id"] for f in g]


@tam_ister
def test_ana_tablo_iki_surumde_ayni():
    for ad in ("indir/blind-spot-regions.csv", "indir/blind-spot-regions.geojson"): assert (TAM / ad).read_bytes() == (IZINLI / ad).read_bytes()
    assert len(tablo(TAM / "indir/other-water-sources-permission-pending.csv")) == 2589


@pytest.mark.skipif(not shutil.which("node"), reason="node yok")
@pytest.mark.parametrize("kok", [pytest.param(TAM, marks=tam_ister), IZINLI], ids=["tam", "izinli"])
def test_sayfanin_sayimi_tabloyla_tutar(kok):
    kod = f"""import {{ say }} from {json.dumps((kok / "hesap.js").as_uri())}; import fs from 'fs'
const o = f => JSON.parse(fs.readFileSync({json.dumps(str(kok / "veri"))} + '/' + f + '.json')), k = o('karneler')
console.log(JSON.stringify(Object.fromEntries(Object.entries(o('ozet').sinirlar).map(([y, s]) => [y, say(k, s)]))))"""
    r = subprocess.run(["node", "--input-type=module", "-e", kod], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8"); assert r.returncode == 0, r.stderr
    js = json.loads(r.stdout); ana = tablo(kok / "indir/blind-spot-regions.csv"); hepsi = {s["area_id"]: [s["wpdx_latest_record"]] for s in ana}
    if kok == TAM:
        for s in tablo(TAM / "indir/other-water-sources-permission-pending.csv"): hepsi[s["area_id"]] += [s[a] for a in B["tarih_sutunu"]]
    assert set(js) == {"1", "2", "3", "5"}
    for y, sayim in js.items():
        esik = f"{2026 - int(y)}-12-30"; kriz = [s for s in ana if int(s["hunger_phase"]) >= 3]
        w = Counter(s["country_code"] for s in kriz if s["wpdx_latest_record"] >= esik); h = Counter(s["country_code"] for s in kriz if max(hepsi[s["area_id"]]) >= esik)
        for u, c in sayim.items(): assert (c["w"]["k"].get("taze", 0), c["h"]["k"].get("taze", 0)) == (w[u], h[u]), (y, u)
        print(y, "yıl: WPdx", sum(w.values()), "| hepsi", sum(h.values()))
        if y == "3": assert (len(kriz), sum(w.values()), sum(h.values()), sum(c["toplu"] for c in sayim.values())) == (tuple(B["tam_3_yil"]) if kok == TAM else (772, 0, 0, 0))


def test_iki_dil_ayni_kodu_kullanir_ve_adres_alt_klasorde_calisir():
    for kok in filter(Path.exists, (TAM, IZINLI)):
        tr, en = ((kok / y).read_text(encoding="utf-8") for y in ("index.html", "en/index.html"))
        assert '<html lang="tr">' in tr and '<html lang="en">' in en and "{{" not in tr + en
        assert re.findall(r'<details id="(\w+)"', tr) == re.findall(r'<details id="(\w+)"', en)
        for s, taban in ((tr, kok), (en, kok / "en")):
            for y in re.findall(r'(?:src|href)="([^"#]+)"', s):
                if y.startswith(("https://", "http://")): continue   # yalnız tıklanan bağlantı ve arama motoru satırı
                assert not y.startswith("/"), y; hedef = (taban / y).resolve(); assert (hedef / "index.html" if hedef.is_dir() else hedef).exists(), y
            assert not re.search(r'<(?:script|img|iframe)[^>]+src="https?:|<link rel="(?:stylesheet|icon|modulepreload)" href="https?:', s)


def test_metin_kurallari():
    """Uzun tire ve şapkalı harf yok, FEWS NET adı başlıkta geçmez."""
    for kok in filter(Path.exists, (TAM, IZINLI)):
        for yol in ("index.html", "en/index.html"):
            s = (kok / yol).read_text(encoding="utf-8"); assert not re.search("[—–âîû]", s), re.findall(".{30}[—–âîû].{10}", s)[:3]
            assert not any("FEWS" in b for b in re.findall(r"<(?:title|h\d)[^>]*>(.*?)</", s))
