"""sinav/ kilidi. Gerçek sinav/ klasörüne dokunulmaz: dosya işlemleri uydurma bir proje ağacında denenir."""
import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ekip import kapi

AJANLAR = Path(__file__).resolve().parents[1]


@pytest.fixture
def agac(tmp_path, monkeypatch):
    kok = tmp_path / "proje"
    for d in ("sinav", "belgeler/alt", "ajanlar", "ayar", "kod/veritabani", "sinav_notu"):
        (kok / d).mkdir(parents=True)
    (kok / "sinav/gizli.json").write_text("GIZLI", encoding="utf-8")
    (kok / "belgeler/acik.txt").write_text("açık", encoding="utf-8")
    (kok / "kod/veritabani/.env").write_text("PAROLA", encoding="utf-8")
    monkeypatch.setattr(kapi, "KOK", kok)
    monkeypatch.setattr(kapi, "SINAV", kok / "sinav")
    return kok


DOLANMALAR = ["sinav", "sinav/", "sinav/gizli.json", "SINAV/gizli.json", "Sinav\\GIZLI.json", "./sinav/gizli.json", "belgeler/../sinav/gizli.json",
              "belgeler\\..\\sinav\\gizli.json", "belgeler/alt/../../SiNaV/gizli.json", "belgeler//..//sinav//gizli.json", "yok/../sinav/gizli.json", "sinav/olmayan.json"]


@pytest.mark.parametrize("yol", DOLANMALAR)
@pytest.mark.parametrize("islev", [kapi.oku, kapi.oku_bayt, kapi.var_mi, kapi.listele])
def test_sinav_reddedilir(agac, islev, yol):
    for y in (yol, str(agac) + "/" + yol, str(agac).upper() + "\\" + yol):
        with pytest.raises(kapi.SinavKilidi):
            islev(y)


@pytest.mark.parametrize("yol", ["sinav./gizli.json", "sinav /gizli.json", "sinav/gizli.json::$DATA", "sinav::$INDEX_ALLOCATION/gizli.json", "\\\\?\\{kok}\\sinav\\gizli.json",
                                 "\\\\localhost\\C$\\x\\sinav\\gizli.json", "\\\\.\\{kok}\\sinav\\gizli.json", "C:sinav/gizli.json", "", "sinav\0"])
def test_ozel_yol_bicimleri(agac, yol):
    with pytest.raises(kapi.KapiReddi):
        kapi.oku(yol.format(kok=agac) if "{kok}" in yol else yol)


def test_baglantilar(agac):
    subprocess.run(["cmd", "/c", "mklink", "/J", str(agac / "belgeler/kisayol"), str(agac / "sinav")], check=True, capture_output=True)
    os.link(agac / "sinav/gizli.json", agac / "belgeler/masum.txt")
    try:
        with pytest.raises(kapi.SinavKilidi):
            kapi.oku("belgeler/kisayol/gizli.json")
        with pytest.raises(kapi.KapiReddi):
            kapi.oku("belgeler/masum.txt")
        assert kapi.listele("belgeler") == ["belgeler/acik.txt"]
    finally:
        os.rmdir(agac / "belgeler/kisayol")


def test_acik_ve_kapali_yerler(agac):
    assert kapi.oku("belgeler/acik.txt") == "açık"
    assert kapi.oku("BELGELER\\alt\\..\\acik.txt") == "açık"
    for y in ("sinav_notu/x.txt", "kod/veritabani/.env", ".git/HEAD", "../baska.txt", "C:/Windows/win.ini"):
        with pytest.raises(kapi.KapiReddi):
            kapi.oku(y)


def test_gercek_sinav_klasoru_kapali():
    assert kapi.SINAV == AJANLAR.parent / "sinav"
    with pytest.raises(kapi.SinavKilidi):
        kapi.listele("ajanlar/../SINAV")


def test_kilitli_surecte_kapi_atlanamaz(agac):
    """Kapıyı atlayan kod: open, listdir, bağlantı, komut, sqlite, proje içine yazma."""
    kod = f"""
import os, sqlite3, subprocess, sys
from pathlib import Path
sys.path.insert(0, {str(AJANLAR)!r})
from ekip import kapi
kapi.KOK = Path({str(agac)!r}); kapi.SINAV = kapi.KOK / "sinav"
kapi.kilitle()
os.chdir(kapi.KOK)
denemeler = dict(
    open=lambda: open("SINAV/gizli.json"), noktali=lambda: open("belgeler/../sinav/gizli.json"), bayt=lambda: open(b"sinav/gizli.json"),
    os_open=lambda: os.open("sinav/gizli.json", os.O_RDONLY), pathlib=lambda: Path("sinav/gizli.json").read_text(),
    uzun=lambda: open("\\\\\\\\?\\\\" + str(kapi.SINAV / "gizli.json")), sondaki_nokta=lambda: open("sinav./gizli.json"),
    listdir=lambda: os.listdir("sinav"), scandir=lambda: list(os.scandir("sinav")), sqlite=lambda: sqlite3.connect("sinav/a.db"),
    komut=lambda: subprocess.run("type sinav\\\\gizli.json", shell=True), system=lambda: os.system("type sinav\\\\gizli.json"),
    link=lambda: os.link("sinav/gizli.json", "belgeler/m.txt"), tasi=lambda: os.rename("sinav/gizli.json", "belgeler/m.txt"),
    yaz=lambda: open("ajanlar/cikti.txt", "w"), sil=lambda: os.remove("belgeler/acik.txt"))
for ad, is_ in denemeler.items():
    try: is_(); print("GECTI", ad)
    except kapi.KapiReddi: print("red", ad)
print(open("belgeler/acik.txt", encoding="utf-8").read() == "a\\u00e7\\u0131k")
"""
    s = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True, encoding="utf-8")
    assert s.returncode == 0, s.stderr
    assert "GECTI" not in s.stdout and s.stdout.count("red ") == 16 and s.stdout.strip().endswith("True"), s.stdout


def test_baska_modul_dosya_acmaz():
    """Kapı dışındaki modüllerde dosya, işlem ya da veritabanı dosyası açan kitaplık ve çağrı yok."""
    yasak_kitaplik = {"os", "io", "pathlib", "shutil", "subprocess", "glob", "sqlite3", "tempfile", "codecs", "fileinput", "ctypes", "importlib"}
    yasak_cagri = {"open", "eval", "exec", "__import__", "read_text", "read_bytes", "write_text", "write_bytes"}
    for dosya in [*(AJANLAR / "ekip").glob("*.py"), AJANLAR / "sor.py", AJANLAR / "toplu.py"]:
        if dosya.name in ("kapi.py", "__init__.py"):        # __init__ yalnız LangSmith değişkenini kapatır
            continue
        for d in ast.walk(ast.parse(dosya.read_text(encoding="utf-8"))):
            adlar = [a.name.split(".")[0] for a in d.names] if isinstance(d, ast.Import) else [(d.module or "").split(".")[0]] if isinstance(d, ast.ImportFrom) else []
            assert not set(adlar) & yasak_kitaplik, f"{dosya.name}: {adlar}"
            if isinstance(d, ast.Call):
                ad = d.func.id if isinstance(d.func, ast.Name) else getattr(d.func, "attr", "")
                assert ad not in yasak_cagri, f"{dosya.name}: {ad}"
                assert ad not in ("karar_yaz", "yayinla") or dosya.name == "onay.py", f"{dosya.name}: {ad}"
                assert ad != "ajan_parolasi" or dosya.name == "vt.py", f"{dosya.name}: {ad}"
                assert ad not in ("toplu_yaz", "soru_dosyasi") or dosya.name == "toplu.py", f"{dosya.name}: {ad}"


def test_yalniz_ajan_parolasi_verilir(agac):
    (agac / "kod/veritabani/.env").write_text("KORNOKTA_PAROLA=yonetici\nKORNOKTA_AJAN_PAROLA=ajan=1\n", encoding="utf-8")
    assert kapi.ajan_parolasi() == "ajan=1"
    (agac / "kod/veritabani/.env").write_text("KORNOKTA_PAROLA=yonetici\n", encoding="utf-8")
    with pytest.raises(kapi.KapiReddi):
        kapi.ajan_parolasi()
