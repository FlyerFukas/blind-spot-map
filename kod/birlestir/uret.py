"""Siteyi ham dosyalardan üretir: yayin/tam (bütün su kaynakları) ve yayin/izinli (yalnız yayın izni açık olanlar). Ayarı ayar/yayin.toml.
Tam sürüm ayar/bekleyen.toml ister, açık depoda o dosya yoktur ve yalnız izinli üretilir.
python -X utf8 kod/birlestir/uret.py             eldeki bütün sürümler
python -X utf8 kod/birlestir/uret.py izinli      yalnız biri
python -X utf8 kod/birlestir/uret.py --ac        üretmeden yerel sunucuda açar: http://localhost:8765 (--sessiz tarayıcıyı açmaz)"""
import json, re, sys, tomllib
from collections import Counter
import kaynaklar as K

KOPYA = ["harita.js", "hesap.js", "stil.css", "simge.svg", "yazi", "paylasim-tr.png", "paylasim-en.png"]   # paylaşım görselini harita/paylasim.mjs çizer
BEKLEYEN_AD = re.compile(K.B["test"]["ad_kalibi"] if K.B else "izin_bekleyen", re.I)   # izinli sürümün hiçbir dosyasında geçemez

def ac():
    """Sürümler alt klasörde açılır (/tam/, /izinli/), yani GitHub Pages'teki /<ad>/ adresi gibi. Kök adres tam sürüme götürür.
    Hiç sürüm üretilmemişse depodaki hazır site (docs/) kök adreste açılır."""
    import functools, http.server, webbrowser
    surumler = [s for s in ("tam", "izinli") if (K.YAYIN / s).exists()]
    class Sunucu(http.server.SimpleHTTPRequestHandler):   # Windows kayıt defteri .js ve .mjs için yanlış tür verebiliyor
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript", ".geojson": "application/geo+json"}
        def do_GET(self):
            if self.path != "/" or not surumler: return super().do_GET()
            self.send_response(302); self.send_header("Location", f"/{surumler[0]}/"); self.end_headers()
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), functools.partial(Sunucu, directory=str(K.YAYIN if surumler else K.KOK / "docs")))
    print(("  ve  ".join(f"http://localhost:8765/{s}/" for s in surumler) or "http://localhost:8765/") + "  (İngilizcesi sonuna en/, kapatmak için Ctrl+C. English: add en/, stop with Ctrl+C)", flush=True)
    if "--sessiz" not in sys.argv: webbrowser.open("http://localhost:8765")
    s.serve_forever()

def agir(k): return k.kurak is not None and k.kurak <= K.KURAK["agir"]

def denetle(karneler, hepsi):
    """Sayılar beklenenle tutmazsa üretim durur. hepsi: bütün kaynaklar sürümde mi."""
    kr = [k for k in karneler if k.aclik.duzey >= K.KRIZ]; b = K.BEKLENEN; ulke = lambda f: {u: sum(f(k) for k in kr if k.ulke == u) for u in K.ULKELER}
    w = Counter(k.hal_wpdx for k in kr); cikan = dict(bolge=len(karneler), kriz=len(kr), wpdx={h: w[h] for h in b["wpdx"]}, yardim_dahil=sum(k.aclik.yardim_dahil for k in karneler), uclu=dict(agir=sum(agir(k) for k in kr), agir_kayitsiz=sum(agir(k) and not k.su["wpdx"].kayit for k in kr)))
    if hepsi: cikan |= dict(taze_hepsi=ulke(lambda k: k.hal_hepsi == "taze"), taze_toplu_haric=ulke(lambda k: k.hal_hepsi == "taze" and not k.taze_yalniz_toplu),
                            sinir_otesi=dict(bolge=sum(k.sinir_otesi is not None for k in kr), kuyu=sum(k.sinir_otesi.kuyu for k in kr if k.sinir_otesi)))
    if cikan != {a: b[a] for a in cikan}: raise SystemExit(f"SAYILAR TUTMUYOR, siteye yazılmadı.\nbeklenen {b}\nçıkan    {cikan}")
    return cikan

def kur(surum, kaynaklar, ayar, veri, ortak):
    """Bir sürümün bütün dosyaları: {yol: bayt}. Diske yazmadan önce denetlenir."""
    import karne, indirme, sayfa, sinir
    karneler, kaynak_gun = veri; hepsi = "taze_hepsi" in K.BEKLENEN and set(kaynaklar) == set(K.SU); m = sayfa.metinler(surum, kaynaklar)
    print(surum, denetle(karneler, hepsi), flush=True)
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode(); fc = lambda x: dict(type="FeatureCollection", features=x)
    en_yeni = lambda k: max((s.en_yeni for s in k.su.values() if s.en_yeni), default=None)
    # d açlık düzeyi, w WPdx'teki, h bütün kaynaklardaki en yeni kaydın günü (YYYYAAGG, yoksa 0). Renk bu günden sayfada bulunur.
    ozellik = lambda k: dict(no=k.no, u=k.ulke, d=k.aclik.duzey, w=K.gun_sayi(k.su["wpdx"].en_yeni)) | (dict(h=K.gun_sayi(en_yeni(k))) if len(kaynaklar) > 1 else {})
    bolge = fc([dict(type="Feature", properties=ozellik(k), geometry=g) for k, g in zip(karneler, ortak["geometri"])])
    # Hal yazılmaz: tazelik sınırına göre harita/hesap.js bulur, sayı iki yerde durmaz.
    karne = {k.no: k.model_dump(mode="json", exclude={"no": True, "hal_wpdx": True, "hal_hepsi": True, "taze_yalniz_toplu": True, "su": {"__all__": {"hal"}}}, exclude_none=True) for k in karneler}
    ozet = dict(olcu_gunu=K.OLCU_GUNU, varsayilan=K.TAZE_YIL, cok_eski_farki=K.ESKI_YIL - K.TAZE_YIL, sinirlar={y: K.sinir(y) for y in ayar["tazelik"]}, toplu_en_az=K.TOPLU_EN_AZ, ulkeler=ortak["kutu"], kaynak_en_yeni=kaynak_gun, nufus=nufus_ozeti(karneler), kuraklik=K.KURAK | dict(ay=indirme.KURAK_AY, haric=K.KURAK_HARIC))
    if not hepsi: ozet.pop("toplu_en_az")
    c = {"veri/bolgeler.json": j(bolge), "veri/karneler.json": j(karne), "veri/ozet.json": j(ozet), ".nojekyll": b""}
    c |= indirme.dosyalar(karneler, ortak["geometri"], m, surum)
    for ad in KOPYA:
        for y in [K.SITE / ad] if (K.SITE / ad).is_file() else sorted((K.SITE / ad).iterdir()): c[y.relative_to(K.SITE).as_posix()] = y.read_bytes()
    c |= {y: s.encode() for y, s in sayfa.sayfalar(surum, m, ayar, c, kaynaklar).items()}
    if not hepsi:
        sizan = [y for y, s in c.items() if BEKLEYEN_AD.search(s.decode("utf-8", "ignore"))]
        if sizan: raise SystemExit(f"İZİNLİ SÜRÜME SIZDI, yazılmadı: {sizan}")
    return c

def nufus_ozeti(karneler):
    """Bölge nüfuslarının toplamı, beş ülke ve ülke ülke. kriz: açlık düzeyi 3 ve üstü olan bölgelerde yaşayan herkes, aç kişi sayısı değildir."""
    def say(kk): return dict(bolgeler=sum(k.nufus or 0 for k in kk), kriz=sum(k.nufus or 0 for k in kk if k.aclik.duzey >= K.KRIZ), bilinmeyen_bolge=sum(k.nufus is None for k in kk))
    return dict(yil=K.NUFUS_YIL, kucuk_km2=K.NUFUS["kucuk_km2"], kucuk_bolge=sum(bool(k.nufus_guvensiz) for k in karneler), hepsi=say(karneler), ulkeler={u: say([k for k in karneler if k.ulke == u]) for u in K.ULKELER})

def yaz(surum, dosyalar):
    kok = K.YAYIN / surum
    for y in [y for y in kok.rglob("*") if y.is_file() and y.relative_to(kok).as_posix() not in dosyalar]: y.unlink()   # önceki üretimden kalan
    for ad, s in dosyalar.items(): y = kok / ad; y.parent.mkdir(parents=True, exist_ok=True); y.write_bytes(s)
    print(f"{kok.relative_to(K.KOK)}: {len(dosyalar)} dosya, {sum(map(len, dosyalar.values())) / 1e6:.1f} MB", flush=True)

def uret(surumler):
    import karne, sinir
    ayar = tomllib.loads(K.AYAR.read_text(encoding="utf-8")); ayar["surum"] = K.B.get("surum", {}) | ayar["surum"]; surumler = surumler or list(ayar["surum"])
    if set(surumler) - set(ayar["surum"]) or K.TAZE_YIL not in ayar["tazelik"]: raise SystemExit(f"ayar/yayin.toml'a bak: sürümler {list(ayar['surum'])}, tazelik {ayar['tazelik']}")
    veri = {s: ([], {}) for s in surumler}; geometri, kutu = [], {}
    for u, ad in K.ULKELER.items():
        f = karne.bolgeler(u); ince, _ = sinir.kucult(f, 0.012); geometri += [sinir.geo(g) for g in ince]
        kutu[u] = dict(kutu=[round(float(x), 2) for x in f.total_bounds])
        for s in surumler:
            _, kk, gun = karne.ulke_karneleri(u, tuple(ayar["surum"][s]), f); assert list(f.fnid) == [k.no for k in kk]
            veri[s][0].extend(kk); veri[s][1][u] = {k: t.date().isoformat() for k, t in gun.items() if t == t}
        print(ad, len(f), "bölge", flush=True)
    ortak = dict(geometri=geometri, kutu=kutu)
    site = {s: kur(s, ayar["surum"][s], ayar, veri[s], ortak) for s in surumler}   # hepsi denetimden geçmeden hiçbiri yazılmaz
    for s, d in site.items(): yaz(s, d)

if __name__ == "__main__": ac() if "--ac" in sys.argv else uret([a for a in sys.argv[1:] if not a.startswith("--")])
