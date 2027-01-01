"""Veritabanını sıfırdan kurar: kabı başlatır, ham dosyaları yükler, temizler, testleri çalıştırır, hazır görünümleri yazar.
Çalıştır: python -X utf8 kod/veritabani/kur.py                         beş ülke, "kornokta" veritabanı
          python -X utf8 kod/veritabani/kur.py --ulke KEN --il Turkana  yalnız bir dilim, "kornokta_deneme" veritabanı
Her şey <ad>_yeni adlı ayrı bir veritabanında kurulur. Bir test kalırsa o silinir, eskisi hiç değişmeden çalışmaya devam eder.
Bütün testler geçerse adları bir anda değişir. Ham dosyalara dokunmaz."""
import argparse, json, os, secrets, subprocess, sys, time
from datetime import date
from pathlib import Path
import psycopg
from psycopg import sql
from yukle import AYAR, ULKELER, KOK, BozukVeri, yukle
sys.path.insert(0, str(KOK / "kod/temizle")); import nufus

ANA = os.environ.get("KORNOKTA_VT", "kornokta")   # asıl veritabanının adı, başka adla denemek için ortam değişkeni
BURASI = Path(__file__).resolve().parent
ENV, PORT = BURASI / ".env", 5439
SURUYOR = BURASI / "KURULUM_SURUYOR.txt"   # yalnız kurulum sürerken durur, başka ağır iş başlatacak olan buna bakar
TEMIZ, HAZIR = KOK / "kod/temizle/sql", BURASI / "sql"


# ---- kap ve bağlantı ----
def parolalar():
    """İlk çalışmada iki parola üretir ve .env'e yazar. Bu dosya .gitignore içinde, depoya girmez."""
    if not ENV.exists(): ENV.write_text(f"KORNOKTA_PAROLA={secrets.token_urlsafe(24)}\nKORNOKTA_AJAN_PAROLA={secrets.token_urlsafe(24)}\n", encoding="utf-8")
    return dict(s.split("=", 1) for s in ENV.read_text(encoding="utf-8").split())


def baglan(vt=ANA, ajan=False, **k):
    p = parolalar(); kim = ("kornokta_ajan", "KORNOKTA_AJAN_PAROLA") if ajan else ("kornokta", "KORNOKTA_PAROLA")
    return psycopg.connect(host="127.0.0.1", port=PORT, dbname=vt, user=kim[0], password=p[kim[1]], **k)


def docker(*a): return subprocess.run(["docker", *a], capture_output=True, text=True, encoding="utf-8", errors="replace")


def kap_baslat():
    parolalar()
    if docker("info").returncode:
        if not hasattr(os, "startfile"): raise SystemExit("Docker çalışmıyor, önce onu başlat")
        print("Docker kapalı, açılıyor", flush=True); os.startfile(Path(os.environ["ProgramFiles"]) / "Docker/Docker/Docker Desktop.exe")
        for _ in range(60):
            time.sleep(3)
            if docker("info").returncode == 0: break
        else: raise SystemExit("Docker üç dakikada açılmadı")
    r = docker("compose", "--env-file", str(ENV), "-f", str(BURASI / "compose.yml"), "up", "-d", "--wait")
    if r.returncode: raise SystemExit(f"kap başlamadı:\n{r.stderr}")


# ---- kurulum ----
def kos(c, yol):
    try: c.execute(yol.read_text(encoding="utf-8"))
    except psycopg.Error as e: raise BozukVeri(f"{yol.name}: {e.diag.message_primary or e}") from e


def ayar_yaz(c, ulkeler, il):
    k, t = AYAR["kural"], AYAR["taze"]
    d = dict(olcu_gunu=AYAR["olcu_gunu"], **t, **{**k, "toplu_gun": json.dumps(k.get("toplu_gun", {}))}, il=il)
    c.execute(sql.SQL("INSERT INTO temiz.ayar ({}) VALUES ({})").format(sql.SQL(",").join(map(sql.Identifier, d)), sql.SQL(",").join(map(sql.Placeholder, d))), d)
    for u in ulkeler:
        b = ULKELER[u]; j = lambda ad: json.dumps(b.get(ad, {}), ensure_ascii=False)
        c.execute("INSERT INTO temiz.ulke (kod, ad, kullanma, yok, pazar_notu) VALUES (%s,%s,%s,%s,%s)", (u, b["ad"], j("kullanma"), j("yok"), b.get("pazar_notu")))
        c.cursor().executemany("INSERT INTO temiz.yore VALUES (%s,%s,%s)", [(u, i, y) for y, ilceler in b.get("yore", {}).items() for i in ilceler])
        c.cursor().executemany("INSERT INTO temiz.il_esi VALUES (%s,%s,%s)", [(u, k, il) for k, il in b.get("il_esi", {}).items()])
        for i, g in enumerate(b["temel_urun"], 1):
            if g not in AYAR["urun_esi"]: raise BozukVeri(f"{u}: temel_urun '{g}' veritabani.toml'daki urun_esi içinde yok")
            c.execute("INSERT INTO temiz.temel_urun VALUES (%s,%s,%s)", (u, i, g))
    c.cursor().executemany("INSERT INTO temiz.konum_siniri VALUES (%s,%s)", AYAR["konum_km"].items())
    c.cursor().executemany("INSERT INTO temiz.bilinen VALUES (%s,%s,%s)", [(t, k, n) for t, b in AYAR["bilinen"].items() for k, n in b.items()])
    c.cursor().executemany("INSERT INTO temiz.bilinen_uyari VALUES (%s,%s,%s,%s,%s)", [(*t.split(", ", 1), *k.rsplit(" ", 1), n) for t, b in AYAR["bilinen_uyari"].items() for k, n in b.items()])
    for g, kaynak in AYAR["urun_esi"].items():
        for ad, urunler in kaynak.items(): c.cursor().executemany("INSERT INTO temiz.urun_esi VALUES (%s,%s,%s)", [(ad, x, g) for x in urunler])


def test_bak(c):
    """Kalan test varsa kurulum durur. Bilinen ve incelenmiş kusurların sayısı ayarda yazılı, fazlası hatadır."""
    r = c.execute("SELECT test, kaynak, bulunan, izinli, aciklama, ornek FROM temiz.test_sonucu WHERE NOT gecti ORDER BY 1, 2").fetchall()
    if r: raise BozukVeri("\n".join(f"TEST KALDI {t} ({k}): {n} bulundu, {i} biliniyordu. {a}. Örnek: {o}" for t, k, n, i, a, o in r))


def adim(ad, t): print(f"  {ad:<22}{time.time() - t:6.1f} sn", flush=True); return time.time()


def kur(vt=ANA, ulkeler=None, il=None, sonrasi=None):
    """Kurulum sürerken SURUYOR dosyasını tutar, hata olsa da kaldırır. Parametreler için: _kur."""
    SURUYOR.write_text(f"{vt} kuruluyor, {time.strftime('%d.%m.%Y %H:%M')} başladı (işlem {os.getpid()}). Bu işlem çalışmıyorsa dosya yarım kalmıştır, silinebilir.\n", encoding="utf-8")
    try: _kur(vt, ulkeler, il, sonrasi)
    finally: SURUYOR.unlink(missing_ok=True)


def _kur(vt, ulkeler, il, sonrasi):
    """sonrasi(c, ad): test için. Her SQL dosyasından sonra çağrılır, veriyi bilerek bozup kurulumun durduğunu denemeye yarar."""
    ulkeler = list(ulkeler or ULKELER); [nufus.hazirla(u) for u in ulkeler]; yeni = f"{vt}_yeni"; bas = t = time.time(); I = sql.Identifier
    with baglan("postgres", autocommit=True) as y:
        if not y.execute("SELECT 1 FROM pg_roles WHERE rolname = 'kornokta_ajan'").fetchone(): y.execute("CREATE ROLE kornokta_ajan LOGIN")
        y.execute(sql.SQL("ALTER ROLE kornokta_ajan PASSWORD {}").format(parolalar()["KORNOKTA_AJAN_PAROLA"]))
        y.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(I(yeni))); y.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(I(yeni)))
        y.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(I(yeni)))   # yarım veritabanına ajan bağlanamasın, izni 3_yetki.sql verir
    try:
        with baglan(yeni) as c:
            c.execute("CREATE EXTENSION postgis; CREATE SCHEMA ham; CREATE SCHEMA temiz; CREATE SCHEMA hazir_tablo; CREATE SCHEMA hazir"); c.commit()
            yukle(c.cursor(), ulkeler); c.execute("ANALYZE"); c.commit(); t = adim("ham", t)
            for y in sorted(TEMIZ.glob("*.sql")):
                kos(c, y)
                if y.name.startswith("0_"): ayar_yaz(c, ulkeler, il)
                if sonrasi: sonrasi(c, y.name)
                if y.name.endswith("testler.sql"): test_bak(c)
                c.commit(); t = adim("temiz " + y.stem, t)
            for y in sorted(HAZIR.glob("*.sql")):
                kos(c, y)
                if sonrasi: sonrasi(c, y.name)
                if y.name.endswith("testler.sql"): test_bak(c)
                c.commit(); t = adim("hazir " + y.stem, t)
    except BaseException:
        if not os.environ.get("KORNOKTA_BIRAK"):
            with baglan("postgres", autocommit=True) as y: y.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(I(yeni)))
        raise
    degistir(vt, yeni); print(f"{vt} hazır, {time.time() - bas:.0f} sn", flush=True)


def degistir(vt, yeni):
    """Eski veritabanının yerine yenisini koyar. Açık bağlantılar kapanır, okuyan yeniden bağlanır."""
    I = sql.Identifier; eski = f"{vt}_eski"
    with baglan("postgres", autocommit=True) as y:
        y.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(I(eski)))
        var = y.execute("SELECT 1 FROM pg_database WHERE datname = %s", (vt,)).fetchone()
        y.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = ANY(%s)", ([vt, yeni],))
        if var: y.execute(sql.SQL("ALTER DATABASE {} RENAME TO {}").format(I(vt), I(eski)))
        y.execute(sql.SQL("ALTER DATABASE {} RENAME TO {}").format(I(yeni), I(vt)))
        if var: y.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(I(eski)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--ulke", help="virgülle: KEN,SOM"); p.add_argument("--il", help="yalnız bu ilin bölgeleri"); p.add_argument("--vt", help="veritabanı adı"); a = p.parse_args()
    if yanlis := set((a.ulke or "").split(",")) - {""} - set(ULKELER): p.error(f"ayar/ulkeler.toml içinde yok: {', '.join(yanlis)}")
    dilim = a.ulke or a.il
    if dilim and a.vt == ANA: p.error("dilim, beş ülkelik veritabanının yerine yazılamaz")
    kap_baslat()
    try: kur(a.vt or ("kornokta_deneme" if dilim else ANA), a.ulke and a.ulke.split(","), a.il)
    except BozukVeri as e: sys.exit(f"KURULMADI, eski veritabanı yerinde duruyor.\n{e}")
