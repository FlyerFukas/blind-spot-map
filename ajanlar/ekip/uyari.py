"""Cevabı doğrudan etkileyen uyarılar. Kod bulur, model karar vermez.

  1. Veri temizlenirken elenen, düzeltilen ya da işaretlenen satırlar: hazir.veri_uyarisi. Sorunun ülke, il, konu ve dönemine uyanlar okunur,
     cevap çıkınca yalnız onu etkileyenler söylenir. 'bilinen' türündekiler yalnız cevaptaki sayıyı etkiliyorsa söylenir.
  2. Verinin kendi içinde kuşkulu hali: bir ilde bütün değerler boş, bir kaynağın bütün kayıtları aynı gün.
  3. Cevaptaki değerin kendisi: bir ayda aşırı sıçrama, iki para birimi birbirini tutmuyor.
"""
import re
from datetime import date

from .arama import kelimeler
from .bicim import AjanSonucu, Konu, Sorgu, Sorun, Uyari
from .durum import Durum, Ortam
from .vt import AYLAR, KAYNAKLAR, Kapsam, Vt, VtHatasi, olcu_gunu, sema, ulke_kosulu, yazi

SICRAMA_KAT = 3         # bir ayda bundan çok kat değişen fiyat kuşkulu
SICRAMA_SPEI = 4        # bir ayda bundan çok oynayan SPEI-3 kuşkulu
KUR_KAT = 2             # iki para birimindeki fiyatın kuru, o ayın ortancasından bu kadar kat ayrıysa kuşkulu
AYNI_GUN_KAYIT = 10     # bu kadar kaydın hepsi aynı günse toplu aktarım say
EN_COK = 4              # bir cevapta en çok kaç temizlik uyarısı
EN_COK_BILINEN = 2      # bunlara ek olarak kaç 'bilinen' uyarı

# Görünümdeki uyari_turu serbest yazı, son biçimdeki "sorun" sabit liste. Önce türe, bulunmazsa açıklamaya bakılır
TUR_SORUN = {"toplu tarih": "toplu_aktarım_tarihi", "toplu değişiklik": "toplu_aktarım_tarihi", "olmayacak tarih": "değer_sınır_dışı", "boş tarih": "eksik_satır", "boş değer": "eksik_satır",
             "ani boş değer": "eksik_satır", "boş konum": "eksik_satır", "bölgeye düşmeyen konum": "konum_ülke_dışında", "ülke dışı konum": "konum_ülke_dışında", "sınır ötesi kuyu": "konum_ülke_dışında",
             "konum kayması": "sütunlar_çelişiyor", "aynı konuma yığılma": "çift_kayıt", "olası kopya": "çift_kayıt", "iki kaynakta ortak kayıt": "çift_kayıt", "çelişen kayıt": "kaynaklar_çelişiyor",
             "çelişen değer": "sütunlar_çelişiyor", "dönem uyumsuzluğu": "gözlem_tahmin_karışması", "eksik bölge": "eksik_satır", "ani sıçrama": "değer_sınır_dışı", "olmayacak değer": "değer_sınır_dışı",
             "aşırı değer": "değer_sınır_dışı", "fiyat sıçraması": "birim_tutarsız", "ani fiyat değişimi": "birim_tutarsız", "birim tutarsızlığı": "birim_tutarsız", "para birimi tutarsızlığı": "birim_tutarsız",
             "çevrilemeyen birim": "birim_tutarsız", "sıfır değer": "boş_yerine_sıfır", "ani sıfır değer": "boş_yerine_sıfır", "yetersiz örtüşme": "eksik_satır", "kullanılmayan kaynak": "eksik_satır"}
SORUN_KELIMESI = [("gelecek_tarih", ("gelecek", "ileri tarih")), ("koordinat_yer_değiştirmiş", ("enlem", "boylam", "koordinat")), ("konum_ülke_dışında", ("konum", "ulke disi", "sinir disi")),
                  ("toplu_aktarım_tarihi", ("toplu", "ayni gun")), ("çift_kayıt", ("cift", "yinelenen", "tekrar")), ("boş_yerine_sıfır", ("sifir",)),
                  ("birim_tutarsız", ("birim", "kur", "para", "dolar", "sicrama", "ondalik")), ("gözlem_tahmin_karışması", ("tahmin",)), ("kaynaklar_çelişiyor", ("kaynaklar", "iki kaynak", "iki kurum")),
                  ("sütunlar_çelişiyor", ("celis", "tutmuyor", "tutarsiz", "uyusm")), ("geçersiz_kod", ("kod", "numara")), ("eksik_satır", ("eksik", "bos")),
                  ("kayıt_eski", ("eski",)), ("kayıt_yok", ("kayit yok",)), ("tek_kurum", ("tek kurum",)), ("ürün_ya_da_tür_karışması", ("urun", "toptan"))]


def _asil_tur(tur: str, aciklama: str) -> str:
    """'bilinen' satırın asıl türü açıklamanın başında yazar: "Bilinen kusur, çift kayıt: ..."."""
    m = re.match("Bilinen kusur, (.+?): ", aciklama) if tur == "bilinen" else None
    return m[1] if m else tur


def _govde(aciklama: str) -> str:
    return re.sub("^Bilinen kusur, .+?: ", "", aciklama)


def sorun_bul(tur: str, aciklama: str) -> str:
    tur = _asil_tur(tur, aciklama)
    if tur in Sorun.__args__ or tur in TUR_SORUN:
        return TUR_SORUN.get(tur, tur)
    for metin in (tur, aciklama):
        duz = f" {' '.join(kelimeler(metin))}"
        for sorun, kokler in SORUN_KELIMESI:
            if any(f" {k}" in duz for k in kokler):
                return sorun
    return "değer_sınır_dışı"


# ---- sorunun yerine ve dönemine uyan temizlik uyarıları ----
def _yer(k: Kapsam) -> str:
    """Uyarı bölgeye, ile ya da bütün ülkeye ait olabilir. Üçünden biri sorulan yeri kapsıyorsa uyar."""
    if not k.yerler:
        return ""
    parca = ["(il IS NULL AND bolge_no IS NULL)"]
    for gorunum, sutunlar in (("bolge_ozet", ("il", "ilce", "yore", "ara_birim")), ("pazar_fiyati", ("pazar",))):
        yerler = " OR ".join(y.kosul() for y in k.yerler if y.sutun in sutunlar)
        if yerler:
            yerler = f"({yerler})" + ulke_kosulu(k, " AND ")
            parca += [f"bolge_no IN (SELECT bolge_no FROM hazir.{gorunum} WHERE {yerler})",
                      f"(bolge_no IS NULL AND il IN (SELECT il FROM hazir.{gorunum} WHERE {yerler}))"]
    parca += [f"il = {yazi(y.ad)}" for y in k.yerler if y.sutun in ("alan", "ust_alan")]
    return "(" + " OR ".join(parca) + ")"


def _yil_geri(gun: str) -> str:
    return f"{int(gun[:4]) - 1}{gun[4:]}".replace("-02-29", "-02-28")


def getir(vt: Vt, konular: list[str], k: Kapsam, d: tuple[str, str] | None) -> tuple[list[dict], str, str]:
    """Aday uyarılar, okuyan SQL ve varsa söylenecek not. Görünüm henüz kurulmadıysa sessizce boş döner."""
    kosul = [f"konu IN ({', '.join(yazi(x) for x in [*konular, 'sınır'])})", ulke_kosulu(k), _yer(k)]
    if d:                                   # donem en yeni satırın günüdür, daha eskiyi de kapsayabilir. Son eleme etkiler() içinde
        kosul.append(f"(donem IS NULL OR donem >= DATE '{_yil_geri(d[0])}')")
    sql = ("SELECT ulke, il, bolge_no, konu, kaynak, donem, uyari_turu, aciklama, satir_sayisi FROM hazir.veri_uyarisi WHERE " + " AND ".join(x for x in kosul if x)
           + " ORDER BY CASE WHEN uyari_turu = 'bilinen' THEN 1 ELSE 0 END, bolge_no NULLS LAST, il NULLS LAST, donem DESC, satir_sayisi DESC")
    try:
        s = vt.calistir(sql, "denetçi", 1000)
    except VtHatasi as h:
        kurulmamis = re.search(r'relation "?hazir\.veri_uyarisi"? does not exist', str(h))
        return [], "", "" if kurulmamis else "Temizlik uyarıları okunamadı, bu cevapta onlara bakılamadı."
    return [r for r in s.satirlar if r.get("aciklama")], s.sql, ""


def _son_aylar(olcu: str, kac: int = 3) -> str:
    n = int(olcu[:4]) * 12 + int(olcu[5:7]) - 1 - kac
    return f"{n // 12}-{n % 12 + 1:02d}"


def _donemi(r: dict) -> tuple[str, str]:
    """Uyarının kapsadığı ilk ve son ay. donem en yeni satırın günüdür: açıklama aralık yazıyorsa o alınır, birden çok satır varsa öncesi bilinmez."""
    ay = r["donem"][:7]
    if m := re.search(r"(\d{4}-\d\d)(?:-\d\d)? ile (\d{4}-\d\d)(?:-\d\d)? aras", r["aciklama"]):
        return min(m[1], ay), max(m[2], ay)
    return ("0000-00" if (r["satir_sayisi"] or 1) > 1 else ay), ay


def _ilgili_yon(r: dict, sorgu: str) -> bool:
    """Su kaydındaki kusur kaydın bir yönünü bozar: tarihi, su var mı bilgisini ya da sayısını. Cevap o yönü kullanmıyorsa etkilenmez."""
    metin = r["aciklama"].lower()
    if "suyun olup olmadığı" in metin or "su var" in metin:
        return bool(re.search("su_var|su_yok|bilinmeyen|su_hali", sorgu))
    if "tarihi" in metin or "aynı güne" in metin:
        return bool(re.search("tarih|yasi|su_hali", sorgu))
    return bool(re.search(r"nokta|kayit|COUNT\(|SUM\(", sorgu))


def etkiler(r: dict, soru_donemi: tuple[str, str] | None, sonuc: list[dict], sonuc_kaynaklari: list[str], sorgu: str, k: Kapsam, olcu: str) -> bool:
    """Bu uyarı bu cevabı doğrudan etkiliyor mu. sonuc boşsa (söylenemez) yalnız soruya bakılır."""
    bilinen = r["uyari_turu"] == "bilinen"
    degerler = [v for s in sonuc for v in s.values()]
    yazilar = [v for v in degerler if isinstance(v, str)]
    if sonuc_kaynaklari and any(a in (r["kaynak"] or "") for a in KAYNAKLAR) and not any(a in r["kaynak"] for a in sonuc_kaynaklari):
        return False                                                                     # cevap o kaynaktan gelmiyor
    if r["konu"] == "sınır" and not (k.yerler and (r["il"] or r["bolge_no"])):
        return False                                                                     # ülke geneli sınır notu belli bir cevabı etkilemez
    pazar_yazili = False
    if m := re.match(r"(.+?) pazarı(?:nda|nın)? (?:(?!için)(.+?) için )?", _govde(r["aciklama"])):   # açıklama pazarı ve ürünü yazıyor
        pazarlar = {y.ad for y in k.yerler if y.sutun == "pazar"} | {s["pazar"] for s in sonuc if isinstance(s.get("pazar"), str)}
        urunler = {s["urun"] for s in sonuc if isinstance(s.get("urun"), str)} or set(k.urunler)
        if pazarlar and m[1] not in pazarlar or m[2] and urunler and m[2] not in urunler:
            return False
        pazar_yazili = bool(pazarlar)
    if r["konu"] == "su" and sorgu and not _ilgili_yon(r, sorgu):
        return False
    if bilinen and r["konu"] == "kuraklık" and "SPEI-3" in r["aciklama"] and not re.search("spei3|sicaklik", sorgu):
        return False                                                                     # kusur cevabın kullanmadığı ölçüde
    if bilinen:
        toplama = bool(re.search(r"\b(COUNT|SUM|AVG)\(", sorgu, re.I))
        if not any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in degerler) and not (r["konu"] == "su" and any(re.fullmatch(r"\d{4}-\d\d-\d\d", v) for v in yazilar)):
            return False                                                                 # cevapta sayı yok. Su kaydında tarih de cevabın sayısıdır
        if r["konu"] == "sınır" or k.yerler and not (r["il"] or r["bolge_no"]):
            return False                                                                 # ülke geneli bilinen kusur, sorulan yerin sayısını değiştirdiği söylenemez
        if r["il"] and not k.yerler and not toplama and not any(r["il"] in v for v in yazilar):
            return False                                                                 # ülke sorusunda adı geçmeyen il
        if r["konu"] != "su" and not toplama and (sorun_bul("bilinen", r["aciklama"]) == "eksik_satır" or r["konu"] == "fiyat" and not pazar_yazili):
            return False                                                                 # değer bulundu: başka satırın boş olması onu değiştirmez
    if not r["donem"]:
        return True
    ilk, son = _donemi(r)
    yillik = bool(re.search("degisim|gecen_yil", sorgu))
    if soru_donemi:
        aralik = [(soru_donemi[0][:7], soru_donemi[1][:7])]
    elif r["konu"] in ("su", "sınır") or r["donem"] > olcu:                              # su kayıtları birikir, her tarih son duruma girer
        return True
    else:
        aylar = {v[:7] for v in yazilar if re.fullmatch(r"\d{4}-\d\d-\d\d", v)}
        aralik = [(a, a) for a in aylar] or [(_son_aylar(olcu), olcu[:7])]              # dönem yazmıyor, cevap da ay vermiyor: en yeni değer
    aralik += [(_yil_geri(a)[:7], _yil_geri(b)[:7]) for a, b in aralik] if yillik else []
    return any(ilk <= b and a <= son for a, b in aralik)


def sec(adaylar: list[dict], sonuc: list[dict], k: Kapsam) -> list[dict]:
    """Aynı türün birçok ildeki uyarısı tek satıra iner. Cevapta adı geçen il ve çok satır başta, 'bilinen' sonda."""
    yazilar = [v for s in sonuc for v in s.values() if isinstance(v, str)]
    adaylar = sorted(adaylar, key=lambda r: (r["uyari_turu"] == "bilinen", not (r["il"] and any(r["il"] in v for v in yazilar)), -(r["satir_sayisi"] or 0)))
    grup: dict[tuple, list[dict]] = {}
    for r in adaylar:
        grup.setdefault((r["uyari_turu"], _asil_tur(r["uyari_turu"], r["aciklama"]), r["konu"], r["kaynak"]), []).append(r)
    secilen, sayi = [], {True: 0, False: 0}
    for g in grup.values():
        bilinen = g[0]["uyari_turu"] == "bilinen"
        if sayi[bilinen] < (EN_COK_BILINEN if bilinen else EN_COK):
            sayi[bilinen] += 1
            secilen.append({**g[0], **({"ayni_turden_baska": len(g) - 1} if len(g) > 1 else {})})
    return secilen


def uyariya(r: dict, konular: list[str]) -> Uyari:
    konu = r["konu"] if r["konu"] in Konu.__args__ else (konular or ["açlık"])[0]
    yer, metin = ", ".join(x for x in (r["il"], r["ulke"]) if x), r["aciklama"].rstrip(".")
    metin = metin if (r["il"] or r["ulke"]) in metin else f"{yer}: {metin}"
    return Uyari(sorun=sorun_bul(r["uyari_turu"] or "", r["aciklama"]), konu=konu, yer=yer, aciklama=metin + (f". Aynı türden {r['ayni_turden_baska']} uyarı daha var" if r.get("ayni_turden_baska") else ""))


# ---- verinin kendi içindeki kuşkulu haller: denetçi her soruda bakar ----
DEGER = {"açlık": ("aclik_duzeyi", "açlık düzeyi"), "su": ("su_nokta_sayisi", "su noktası kaydı"), "fiyat": ("fiyat_kg", "temel tahıl fiyatı"), "kuraklık": ("spei3", "kuraklık değeri")}


def _say(adlar: list[str]) -> str:
    return ", ".join(adlar[:3]) + (f" ve {len(adlar) - 3} il daha" if len(adlar) > 3 else "")


def bos_iller(vt: Vt, konu: str, k: Kapsam, yer_kosulu, d: tuple[str, str] | None) -> tuple[list[Uyari], Sorgu | None]:
    """İldeki bütün bölgelerde değer boş mu. Su ve fiyat birçok ilde olağan olarak boştur, onlara yalnız il sorulunca bakılır."""
    if konu in ("su", "fiyat") and not any(y.sutun == "il" for y in k.yerler):
        return [], None
    sutun, ad = DEGER[konu]
    gorunum = "kuraklik_aylik" if konu == "kuraklık" and d else "bolge_ozet"
    kosul = " AND ".join(x for x in (yer_kosulu(gorunum, k), f"ay BETWEEN DATE '{d[0]}' AND DATE '{d[1]}'" if gorunum == "kuraklik_aylik" else "") if x)
    s = vt.calistir(f"SELECT ulke, il, count(DISTINCT bolge_no) AS bolge FROM hazir.{gorunum}" + (f" WHERE {kosul}" if kosul else "")
                    + f" GROUP BY ulke, il HAVING count({sutun}) = 0 AND count(DISTINCT bolge_no) > 1 ORDER BY bolge DESC", "denetçi")
    r = [x for x in s.satirlar if x.get("il")]
    if not r:
        return [], None
    return [Uyari(sorun="eksik_satır", konu=konu, yer=k.yazi, aciklama=f"{_say([x['il'] for x in r])}: ildeki bütün bölgelerde {ad} boş. Bu bir eksiktir, sıfır ya da sorun yok demek değildir")], Sorgu(no=1, metin=s.sql, sonuc=r)


def ayni_gun(vt: Vt, k: Kapsam, kosul: str) -> tuple[list[Uyari], Sorgu | None]:
    s = vt.calistir("SELECT ulke, il, kaynak, min(en_eski_tarih) AS gun, sum(kayit_sayisi) AS kayit FROM hazir.su_kaydi" + (f" WHERE {kosul}" if kosul else "")
                    + f" GROUP BY ulke, il, kaynak HAVING min(en_eski_tarih) = max(en_yeni_tarih) AND sum(kayit_sayisi) >= {AYNI_GUN_KAYIT} ORDER BY kayit DESC", "denetçi")
    r = [x for x in s.satirlar if x.get("il") and x.get("gun")]
    if not r:
        return [], None
    metin = ", ".join(f"{x['il']} ({x['kaynak']}, {x['kayit']} kayıt, {x['gun']})" for x in r[:3]) + (f" ve {len(r) - 3} yer daha" if len(r) > 3 else "")
    return [Uyari(sorun="toplu_aktarım_tarihi", konu="su", yer=k.yazi, aciklama=f"Bütün kayıtlar aynı güne yazılmış: {metin}. Bu gün toplu aktarım günü olabilir, sahaya gidildiğini göstermez")], Sorgu(no=1, metin=s.sql, sonuc=r)


# ---- cevaptaki değerin kendisi ----
def _aylar(satirlar: list[dict], sutun: str, d: tuple[str, str] | None) -> str:
    gunler = sorted({r[sutun] for r in satirlar if re.fullmatch(r"\d{4}-\d\d-\d\d", str(r.get(sutun)))})
    return f"{sutun} IN ({', '.join(f'DATE {yazi(g)}' for g in gunler[:40])})" if gunler else f"{sutun} BETWEEN DATE '{d[0]}' AND DATE '{d[1]}'" if d else ""


def _ay_yaz(t: str) -> str:
    return f"{date.fromisoformat(t):%Y-%m}"


def _komsu(vt: Vt, gorunum: str, secim: str, deger: str, zaman: str, grup: str, yer: str, aylar: str, aralik: str, kosul: str):
    """Cevabın aylarındaki değeri bir önceki ve bir sonraki dönemle yan yana getirir."""
    pencere = f"OVER (PARTITION BY {grup} ORDER BY {zaman})"
    ic = (f"SELECT {secim}, {zaman}, {deger}, lag({deger}) {pencere} AS onceki, lag({zaman}) {pencere} AS onceki_ay, lead({deger}) {pencere} AS sonraki, "
          f"lead({zaman}) {pencere} AS sonraki_ay FROM hazir.{gorunum} WHERE {deger} IS NOT NULL" + (f" AND {yer}" if yer else ""))
    parca = [f"({b}_ay BETWEEN {zaman} - INTERVAL '{aralik}' AND {zaman} + INTERVAL '{aralik}' AND {kosul.format(a=deger, b=b)})" for b in ("onceki", "sonraki")]
    return vt.calistir(f"SELECT * FROM ({ic}) AS x WHERE " + (f"{aylar} AND " if aylar else "") + f"({' OR '.join(parca)}) ORDER BY {zaman} DESC", "denetçi", 1000)


KAT = f"{{a}} > 0 AND {{b}} > 0 AND ({{a}} > {SICRAMA_KAT} * {{b}} OR {{b}} > {SICRAMA_KAT} * {{a}})"


def _ayni_satir(r: dict, satirlar: list[dict]) -> bool:
    """Cevap satırı ürün, tür ya da kaynağı yazıyorsa yalnız o serinin sıçraması söylenir."""
    return any(all(s.get(c) in (None, r.get(c)) for c in ("pazar", "urun", "tur", "kaynak", "il", "bolge_adi", "ay", "ceyrek")) for s in satirlar)


def cevabi_denetle(vt: Vt, sorgu: str, satirlar: list[dict], k: Kapsam, d: tuple[str, str] | None, yer_kosulu) -> tuple[list[Uyari], list[Sorgu]]:
    """Cevabın geldiği satırlara bakar. yer_kosulu(görünüm) sorunun yerini SQL koşulu olarak verir."""
    uyarilar, sorgular = [], []

    degerler = {v for r in satirlar for v in r.values() if isinstance(v, (int, float)) and not isinstance(v, bool)}

    def ekle(s, sorun, konu, deger, yaz):
        r = [x for x in s.satirlar if x.get("onceki_ay") or x.get("sonraki_ay") or x.get("kur")]
        r = [x for x in r if x[deger] in degerler and _ayni_satir(x, satirlar)][:3]          # yalnız cevapta geçen değer
        uyarilar.extend(Uyari(sorun=sorun, konu=konu, yer=k.yazi, aciklama=yaz(x)) for x in r)
        if r:
            sorgular.append(Sorgu(no=1, metin=s.sql, sonuc=r))

    def komsu_yaz(x, deger, zaman):
        """Sıçramanın hangi komşuyla olduğu: önce önceki dönem."""
        def uzak(b):
            return x[b] and (max(x[b], x[deger]) > SICRAMA_KAT * min(x[b], x[deger]) if deger != "spei3" else abs(x[b] - x[deger]) > SICRAMA_SPEI)
        b = "onceki" if uzak("onceki") else "sonraki"
        return f"{_ay_yaz(x[b + '_ay'])} için {x[b]}, {_ay_yaz(x[zaman])} için {x[deger]}"

    if "hazir.pazar_fiyati" in sorgu:
        pazarlar = sorted({r["pazar"] for r in satirlar if isinstance(r.get("pazar"), str)})
        yer = " AND ".join(x for x in (yer_kosulu("pazar_fiyati"), f"pazar IN ({', '.join(yazi(p) for p in pazarlar[:20])})" if pazarlar else "") if x)
        aylar = _aylar(satirlar, "ay", d) or "en_yeni"
        if yer and (pazarlar or k.yerler):
            secim = "pazar, urun, tur, kaynak, para, en_yeni"
            ekle(_komsu(vt, "pazar_fiyati", secim, "fiyat", "ay", "ulke, pazar_no, urun, tur, kaynak, kurum, mense, satis_birimi", yer, aylar, "1 month", KAT), "birim_tutarsız", "fiyat", "fiyat",
                 lambda x: f"{x['pazar']}, {x['urun']} ({x['tur']}, {x['kaynak']}) fiyatı bir ayda aşırı değişmiş: {komsu_yaz(x, 'fiyat', 'ay')} {x['para']}. İkisinden biri yanlış olabilir")
            dolar = next((c for c in sema(vt).get("pazar_fiyati", {}) if re.search("dolar|usd", c)), None)
            if dolar:
                ulke = ulke_kosulu(k, " AND ")
                ekle(vt.calistir(
                    f"WITH kurlar AS (SELECT ulke AS u, para AS p, ay AS a, percentile_cont(0.5) WITHIN GROUP (ORDER BY fiyat / {dolar}) AS kur FROM hazir.pazar_fiyati WHERE fiyat > 0 AND {dolar} > 0{ulke} GROUP BY ulke, para, ay) "
                    f"SELECT pazar, urun, tur, kaynak, ay, fiyat, para, {dolar} AS dolar, round(CAST(kur AS numeric), 2) AS kur FROM hazir.pazar_fiyati JOIN kurlar ON ulke = u AND para = p AND ay = a "
                    f"WHERE {yer} AND {aylar} AND fiyat > 0 AND {dolar} > 0 AND (fiyat / {dolar} > {KUR_KAT} * kur OR kur > {KUR_KAT} * fiyat / {dolar})", "denetçi", 200), "birim_tutarsız", "fiyat", "fiyat",
                    lambda x: f"{x['pazar']}, {x['urun']}, {_ay_yaz(x['ay'])}: iki para birimi birbirini tutmuyor. {x['fiyat']} {x['para']} ile {x['dolar']} dolar yazılmış, o ayın olağan kuru {x['kur']}. İkisinden biri yanlış olabilir")
        paralar = sorted({r["para"] for r in satirlar if isinstance(r.get("para"), str)})
        if len(paralar) > 1 and len(k.ulkeler) == 1:
            uyarilar.append(Uyari(sorun="birim_tutarsız", konu="fiyat", yer=k.yazi, aciklama=f"Cevaptaki fiyatlar tek para biriminde değil ({', '.join(paralar)}), birbiriyle kıyaslanamaz"))
    if "hazir.su_fiyati" in sorgu:
        ekle(_komsu(vt, "su_fiyati", "ulke, il", "fiyat_dolar_200l", "ceyrek", "ulke, il", yer_kosulu("su_fiyati"), _aylar(satirlar, "ceyrek", d) or "ceyrek = (SELECT max(ceyrek) FROM hazir.su_fiyati)", "3 months", KAT),
             "birim_tutarsız", "fiyat", "fiyat_dolar_200l", lambda x: f"{x['il']} kuyu başı su fiyatı bir çeyrekte aşırı değişmiş: {komsu_yaz(x, 'fiyat_dolar_200l', 'ceyrek')} dolar. İkisinden biri yanlış olabilir")
    if re.search(r"\bspei", sorgu):
        ay = _aylar(satirlar, "ay", d) or _aylar([{"ay": r.get("kuraklik_ayi")} for r in satirlar], "ay", None) or "ay = (SELECT max(ay) FROM hazir.kuraklik_aylik)"
        ekle(_komsu(vt, "kuraklik_aylik", "bolge_adi, il", "spei3", "ay", "bolge_no", yer_kosulu("kuraklik_aylik"), ay, "1 month", f"abs({{a}} - {{b}}) > {SICRAMA_SPEI}"), "değer_sınır_dışı", "kuraklık", "spei3",
             lambda x: f"{x['bolge_adi']} için SPEI-3 bir ayda aşırı değişmiş: {komsu_yaz(x, 'spei3', 'ay')}. İkisinden biri yanlış olabilir")
    return uyarilar, sorgular


# ---- grafik adımı ----
def dugum(d: Durum, ortam: Ortam) -> dict:
    """SQL ajanından ya da "söylenemez" kararından sonra, yazardan önce çalışır."""
    from .denetci import _yer_kosulu, donem             # denetçi bu dosyayı kullanıyor

    s, k, vt = AjanSonucu(**d["sonuc"]), ortam.kapsam or Kapsam(), ortam.vt
    satirlar = (s.alanlar.get("satirlar") or [s.alanlar]) if s.alanlar else []
    sorgu, zaman = s.sorgular[0].metin if s.sorgular else "", donem(d["soru"])
    bulunan, sorgular = [], []
    if satirlar:
        bulunan, sorgular = cevabi_denetle(vt, sorgu, satirlar, k, zaman, lambda g: _yer_kosulu(g, k))
    secilen = []
    if not d.get("soylenemez") or k.yerler and d["soylenemez"] not in ("kapsam_dışı", "konu_veride_yok"):
        olcu, adlar = olcu_gunu(vt), [x.ad for x in s.kaynaklar]
        secilen = sec([r for r in d.get("uyari_adaylari", []) if etkiler(r, zaman, satirlar, adlar, sorgu, k, olcu)], satirlar, k)
    if secilen:
        sorgular.append(Sorgu(no=1, metin=d["uyari_sorgusu"], sonuc=secilen))
    temizlik = [uyariya(r, d["konular"]) for r in secilen]
    return {"uyarilar": [u.model_dump() for u in [*bulunan, *temizlik]] + d["uyarilar"], "dikkat": [u.aciklama for u in [*bulunan, *temizlik]],
            "temizlik": [u.aciklama for u in temizlik], "denetim_sorgulari": [q.model_dump() for q in sorgular] + d["denetim_sorgulari"]}
