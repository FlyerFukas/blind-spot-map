"""Sayfaları kurar: harita/index.html kalıbı + harita/metin.toml + onaylı sorular -> Türkçe kök sayfa ve İngilizce /en/ sayfası."""
import html, json, re, tomllib
from hashlib import sha256
import kaynaklar as K

DILLER = ("tr", "en")
AYLAR = {"tr": "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split(),
         "en": "January February March April May June July August September October November December".split()}
oku = lambda y: tomllib.loads(y.read_text(encoding="utf-8"))

def gun(t, dil): y, a, g = t.split("-"); return f"{int(g)} {AYLAR[dil][int(a) - 1]} {y}"
def doldur(m, d): return re.sub(r"\{(\w+)\}", lambda x: str(d.get(x[1], x[0])), m)   # bilinmeyen yer olduğu gibi kalır, sayfada harita.js doldurur

def metinler(surum, kaynaklar):
    """Sürüme giren metinler, dile göre. İzinli sürümde kendi karşılığı olan metin onunla değişir, dışarıda kalan kaynağın metni hiç alınmaz."""
    ham = oku(K.SITE / "metin.toml"); c = {}
    for bolum in ("metin", "su"): ham[bolum] |= K.B.get(bolum, {})   # bekleyen kaynakların metni, dosyası yoksa boş
    ham["sutun"] += K.B.get("sutun", [])
    for x in K.B.get("not", []): ham["not"].insert(x["yer"], x)
    girer = lambda x: x.get("surum", surum) == surum and x.get("kaynak", "wpdx") in kaynaklar
    for dil in DILLER:
        sec = lambda x, ek="": x.get(f"{surum}_{dil}{ek}", None if ek and f"{surum}_{dil}" in x else x.get(dil + ek))
        dilde = lambda v: v[dil] if isinstance(v, dict) else v
        m = {a: sec(x) for a, x in ham["metin"].items() if girer(x)}
        m |= {a + "_1": sec(x, "_1") for a, x in ham["metin"].items() if girer(x) and sec(x, "_1")}
        c[dil] = dict(metin=m, ulke={u: v[dil] for u, v in ham["ulke"].items()}, aylar=AYLAR[dil], su={k: {a: dilde(v) for a, v in ham["su"][k].items()} for k in kaynaklar},
                      notlar=[sec(x) for x in ham["not"] if girer(x)], sutun=[dict(dosya=x["dosya"], ad=x["ad"], ne=x[dil]) for x in ham["sutun"] if x["dosya"] == "ana" or surum == "tam"])
    return c

# --- Onaylı sorular ---
_A = "|".join(AYLAR["tr"])
SAYI = re.compile(rf"(?:\b\d{{1,2}} )?\b(?:{_A})\b(?:-(?:{_A})\b)?(?: \d{{4}}\b)?|(?<![\w-])-?\d+(?:\.\d{{3}})*(?:,\d+)?|(?<=\d-)\d+(?:,\d+)?")

def ingilizce(x):
    """Türkçe sayı ya da tarihi İngilizce yazar: 4.700 -> 4,700; -1,90 -> -1.90; 23 Ocak 2025 -> 23 January 2025."""
    if re.search(_A, x): return re.sub(_A, lambda a: AYLAR["en"][AYLAR["tr"].index(a[0])], x)
    return x.translate(str.maketrans(".,", ",."))

def alanlar(s):
    r = dict(soru=s["soru"], rapor=s["rapor"]["ad"], ne_diyor=s["rapor"]["ne_diyor"], cevap=s["ilk_deneme"]["cevap"], sinir=s["cevabin_siniri"])
    return r | ({"neden": s["soyleyemez_nedeni"]["aciklama"]} if s["soyleyemez_nedeni"] else {})

def iz(s): return sha256(json.dumps({a: SAYI.sub("#", m) for a, m in alanlar(s).items()}, ensure_ascii=False).encode()).hexdigest()[:10]

def cevir(s, en):
    """İngilizce kalıba Türkçe metindeki sayıları yerleştirir. Sayı atlanırsa ya da Türkçe cümle değiştiyse durur."""
    if en["iz"] != iz(s): raise SystemExit(f"{s['id']}: Türkçesi değişmiş. harita/sorular_en.toml içindeki çeviriyi gözden geçir, sonra iz = \"{iz(s)}\" yaz.")
    c = {}
    for a, m in alanlar(s).items():
        t = SAYI.findall(m); kullanilan = {int(x) for x in re.findall(r"\{(\d+)\}", en[a])}
        if kullanilan != set(range(1, len(t) + 1)): raise SystemExit(f"{s['id']} {a}: Türkçede {len(t)} sayı var, İngilizcede kullanılan {sorted(kullanilan)}")
        c[a] = re.sub(r"\{(\d+)\}", lambda x: ingilizce(t[int(x[1]) - 1]), en[a])
    return c

def sorular(surum, kaynaklar):
    """Cevabı izni netleşmemiş dosyaya dayanan soru, o dosya sürüme girmiyorsa çıkmaz: karar sorunun kendi 'veri' listesinden verilir. ayar/yayin.toml'daki cikan_sorular da çıkar."""
    d = json.loads((K.KOK / "sorular/sorular.json").read_text(encoding="utf-8")); hepsi = d["sorular"]; en = oku(K.SITE / "sorular_en.toml")
    acik = lambda s: s["id"] not in K.B.get("cikan_sorular", []) if surum == "tam" else (s["id"] not in oku(K.KOK / "ayar/yayin.toml").get("cikan_sorular", []) and not any("izin_bekleyen" in v["dosya"] for v in s["veri"]))
    def turkce(s):
        """Onaylı metin. Çeviri dosyasında soru_tr varsa başlıkta o görünür, sayıları yine onaylı sorudan gelir."""
        a = alanlar(s); t = SAYI.findall(s["soru"]); g = en[s["id"]].get("soru_tr")
        return a | (dict(soru=re.sub(r"\{(\d+)\}", lambda x: t[int(x[1]) - 1], g)) if g else {})
    return [dict(s=s, tr=turkce(s), en=cevir(s, en[s["id"]])) for s in hepsi if acik(s)], d.get("secilen", len(hepsi)), en["veri_adi"]   # secilen: açık depoda dosyada olmayan sorular da sayılır

def soru_html(liste, veri_adi, dil, m, ulke):
    t = m["metin"]; kod = {ad: u for u, ad in K.ULKELER.items()}; h = []
    yaz = lambda x: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(x, quote=False))
    for q in liste:
        s, a = q["s"], q[dil]; olmaz = "neden" in a
        veri = ", ".join(dict.fromkeys(veri_adi.get(v["kaynak"], {}).get(dil, v["kaynak"]) for v in s["veri"]))
        h.append(f'<details id="{s["id"].lower()}"{" open" if olmaz else ""}><summary><b>{ulke[kod[s["ulke"]]]}.</b> {yaz(a["soru"])}{f"<span class=soylemez>{t["s_soyleyemez"]}</span>" if olmaz else ""}</summary>'
                 f'<p class="cevap">{yaz(a["cevap"])}</p>' + (f'<p><b>{t["s_neden"]}</b> {yaz(a["neden"])}</p>' if olmaz else "") +
                 f'<p><b>{t["s_sinir"]}</b> {yaz(a["sinir"])}</p>'
                 f'<p><b>{t["s_rapor"]}</b> {s["rapor"]["kurum"]}, <a href="{html.escape(s["rapor"]["adres"])}">{yaz(a["rapor"])}</a>. {yaz(a["ne_diyor"])}</p>'
                 f'<p><b>{t["s_veri"]}</b> {veri}. {doldur(t["s_veri_gun"], dict(gun=gun(s["ilk_deneme"]["tarih"], dil)))}</p></details>')
    return "\n    ".join(h)

def indir_html(m, dosyalar, kok, dil):
    boy = lambda n: f"{n / 1e6:.1f} MB".replace(".", "," if dil == "tr" else ".") if n > 1e6 else f"{max(1, round(n / 1000))} KB"
    bag = lambda ad, k: f'<li><a href="{kok}indir/{ad}" download>{m["metin"][k]}</a> <small>{boy(len(dosyalar["indir/" + ad]))}</small></li>'
    dl = lambda d: "<dl>" + "".join(f'<dt><code>{x["ad"]}</code></dt><dd>{x["ne"]}</dd>' for x in m["sutun"] if x["dosya"] == d) + "</dl>"
    t = m["metin"]; tam = "indir_bekleyen" in t
    return ("<ul>" + bag(K.CSV, "indir_csv") + bag(K.GEOJSON, "indir_geojson") + bag(K.BENIOKU, "indir_benioku") + "</ul>" +
            (f'<ul>{bag(K.CSV_BEKLEYEN, "indir_bekleyen")}</ul><p class="kucuk">{t["indir_bekleyen_not"]}</p>' if tam else "") +
            f'<p class="kucuk">{t["indir_izin"]}</p><details><summary>{t["indir_sutun"]}</summary>{dl("ana")}{f"<p><b>{t["indir_bekleyen"]}</b></p>{dl("bekleyen")}" if tam else ""}</details>')

def yapim_html(dil):
    """"Nasıl yapıldı" bölümü: giriş cümlesi ve başlık başına ad, açıklama listesi."""
    y = oku(K.SITE / "metin.toml")["yapim"]; e = lambda x: html.escape(x, quote=False)
    return f'<p>{e(y["giris"][dil])}</p>\n    <div class="uc">' + "".join(
        f'<div><h3>{e(b[dil])}</h3><dl>' + "".join(f'<dt>{e(x[dil]["ad"])}</dt><dd>{e(x[dil]["aciklama"])}</dd>' for x in b["madde"]) + "</dl></div>" for b in y["baslik"]) + "</div>"

def sayfalar(surum, m, ayar, dosyalar, kaynaklar):
    """{dosya yolu: içerik}. Kalıptaki {{ad}} yerlerine değer, içi boş data-m="ad" öğelerine metin girer."""
    kalip = (K.SITE / "index.html").read_text(encoding="utf-8")
    for ad, kalir in dict(tam=surum == "tam", izinli=surum == "izinli", taslak=ayar["taslak"]).items():
        kalip = re.sub(rf"<!--{ad}-->(.*?)<!--/{ad}-->", r"\1" if kalir else "", kalip, flags=re.S)
    liste, toplam, veri_adi = sorular(surum, kaynaklar); c = {}
    for dil in DILLER:
        en = dil == "en"; t = m[dil]["metin"]; oteki = "tr" if en else "en"
        sabit = dict(gun=gun(K.OLCU_GUNU, dil), n=len(liste), toplam=toplam, kalan=toplam - len(liste), varsayilan=K.TAZE_YIL, fark=K.ESKI_YIL - K.TAZE_YIL)
        ilk = sabit | dict(kriz=K.BEKLENEN["kriz"], uc=K.BEKLENEN["uclu"]["agir_kayitsiz"], yil=K.TAZE_YIL, yil2=K.ESKI_YIL, yil_ad="years" if en else "yıl", son_yil=f"last {K.TAZE_YIL} years" if en else f"son {K.TAZE_YIL} yıl")
        # Yalnız sayfada harita.js'nin kullanacağı metinler gömülür, sabit sayılar şimdiden yerleştirilir.
        js = m[dil] | dict(metin={a: doldur(v, {x: sabit[x] for x in ("gun", "varsayilan", "fark", "toplam", "kalan")} if a in ("taslak", "soru_not") else {}) for a, v in t.items() if not a.startswith(("s_", "indir_"))}); js.pop("sutun")
        js["metin"]["soru_not"] = doldur(js["metin"]["soru_not"], dict(n=len(liste))); js["metin"]["soru_baslik"] = doldur(t["soru_baslik"], sabit)
        d = dict(dil=dil, kok="../" if en else "", adres=ayar["adres"], dil_yolu="en/" if en else "", yerel="en_GB" if en else "tr_TR", oteki_dil=oteki, oteki_yol="../" if en else "en/", oteki_ad="Türkçe" if en else "English",
                 metin=json.dumps(js, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"), sorular=soru_html(liste, veri_adi, dil, m[dil], m[dil]["ulke"]), yapim=yapim_html(dil), indirmeler=indir_html(m[dil], dosyalar, "../" if en else "", dil),
                 **{a: html.escape(t[a]) for a in ("baslik", "aciklama", "gorsel_aciklama", "harita", "ulkeye_git", "karne_ad")}, taslak_eki=t["taslak_eki"] if ayar["taslak"] else "")
        s = re.sub(r'(data-m="(\w+)"[^>]*>)(?=</)', lambda x: x[1] + doldur(t[x[2]], ilk), kalip)
        s = re.sub(r"\{\{(\w+)\}\}", lambda x: d[x[1]], s)
        c["en/index.html" if en else "index.html"] = s
    return c
