"""SQL ajanı: sorguyu model yazar, kod kapısı (sqlkapi) denetler, vt çalıştırır ve kaydeder.

En çok sql_tur tur. Her turda modele bir önceki sorgusunun neden olmadığı söylenir: reddedildi, hata verdi, boş döndü, sınırı aştı.
Turlar biterse cevap uydurulmaz, "bilmiyoruz" denir.
"""
from pydantic import BaseModel, Field

from .arama import kelimeler
from .bicim import AjanSonucu, Sorgu, alanlara_indir, eksik_alanlar, tipe_uyar
from .durum import Durum, Ortam
from .model import BicimHatasi
from .sqlkapi import SqlReddi
from .vt import Kapsam, Sonuc, VtHatasi, kaynaklari_bul, olcu_gunu, sema_metni, yazi


class SqlTaslak(BaseModel):
    plan: str = Field(max_length=300)
    sql: str = Field(max_length=2500)


TALIMAT = """PostgreSQL için tek bir SELECT yazarsın. Soruyu cevaplama, yalnız cevabı getirecek sorguyu yaz.

KURALLAR
- Yalnız aşağıdaki görünümler ve sütunlar var. Başka sütun uydurma.
- plan: hangi görünüm, hangi süzgeç, hangi hesap, en çok yirmi kelime.
- Soru yer adı veriyorsa aşağıdaki YER satırındaki koşulu aynen kullan. Ülke süzgecini unutma.
- Kaç bölge sorusu bolge_ozet'ten count(*) ile sayılır. Sayıyı kodla say, satırları listeleyip bırakma.
- En yüksek, en yeni, ilk beş gibi sorularda ORDER BY ve LIMIT kullan, sıralanan sütunu ve ölçünün ayını da seç.
- Tek sayı istense de o sayının ayını ya da tarihini de seç: açlıkta gozlem_ayi, fiyatta ay, kuraklıkta ay ya da kuraklik_ayi. Sayarken max(gozlem_ayi) yaz.
- Boş (NULL) veri yok demektir. coalesce(..., 0) yazma. "yok" değeri suyun olmadığını değil kaydın olmadığını söyler.
- Krizde sorulursa krizde sütununu kullan. "Son üç yılda kaydı olan" su_yasi = '0-3 yıl' demektir, "beş yıldan eski" su_yasi = '5+ yıl'.
- su_kaydi'nda bölge başına birkaç satır (kaynak) var: bölge sayarken count(DISTINCT bolge_no), kayıt toplarken sum(kayit_sayisi).
- pazar_fiyati'nda aynı pazar ve ay için birkaç satır olabilir. max ya da avg alma, satırları seç: urun, kaynak, ay, fiyat, para. tur yazılmamışsa perakende al. Son fiyat için en_yeni kullan. Yıllık değişim yillik_degisim sütununda hazır.
- su_fiyati'nda dönem sorulmuyorsa son çeyreği al: ceyrek = (SELECT max(ceyrek) FROM hazir.su_fiyati). Karşılaştırırken satırları sırala, max alma.
- Aylar ayın ilk günüdür: DATE '2026-09-01' Eylül 2026. Bugün için TARİH satırını kullan.
- Kuraklık için spei3 kullan (soru on iki ay demiyorsa). Eksi ise kurak, en küçük değer en kurak. Belli bir ay soruluyorsa kuraklik_aylik, sorulmuyorsa bolge_ozet.
- "En ... hangisi" sorusunda ORDER BY yanına LIMIT 1 koy, sayı yazıyorsa o sayıyı. Eşit olanlar kendiliğinden gelir.
- Sütunlara Türkçe, kısa takma ad ver (AS bolge_sayisi).
- ALANLAR yazıyorsa her alan için bir sütun döndür ve AS ile o adı aynen ver. Ay, kaynak gibi ek sütun olabilir. Değer veriden seçilir ya da hesaplanır, elle yazılmaz (5 AS sayi olmaz).
- Alanlar iki ayrı yeri ya da ayı istiyorsa tek satırda yan yana getir: max(fiyat) FILTER (WHERE pazar = 'A') AS a_fiyati, max(fiyat) FILTER (WHERE pazar = 'B') AS b_fiyati.

ÖRNEKLER
Soru: Uganda'da krizde kaç bölge var?
SELECT count(*) AS bolge_sayisi, max(gozlem_ayi) AS gozlem_ayi FROM hazir.bolge_ozet WHERE ulke = 'Uganda' AND krizde
Soru: Nijerya'da en eski su kaydı hangi beş bölgede?
SELECT bolge_adi, su_son_tarih FROM hazir.bolge_ozet WHERE ulke = 'Nijerya' AND su_son_tarih IS NOT NULL ORDER BY su_son_tarih LIMIT 5

GÖRÜNÜMLER
{sema}"""


EN_AZ_SN = 120          # bundan az süre kaldıysa alan düzeltmesi istenmez, eldekiyle yazıma geçilir


def _sade(ad: str) -> str:
    return " ".join(kelimeler(ad))


def _bos(satirlar: list[dict]) -> bool:
    return not satirlar or all(v is None for r in satirlar for v in r.values())


def ipucu(s: Sonuc, soru: str, istenen: list[dict] = []) -> str:
    """Çalışan ama soruya uymadığı koddan belli olan sorgu. Modele bir kez söylenir."""
    if "en" in kelimeler(soru) and s.temiz.sirali and not s.temiz.sinir and len(s.satirlar) > 10:
        return "Soru en baştakini istiyor, sorgu hepsini döndürdü. Kaç tane istendiyse o kadar, yazmıyorsa LIMIT 1 koy. Eşit olanlar kendiliğinden gelir."
    k = kelimeler(soru)
    if s.temiz.satir_sayiyor and len(s.temiz.gorunumler) == 1:
        g, = s.temiz.gorunumler
        if g == "su_kaydi":
            return ("su_kaydi'nda satır kayıt değil, bölge ve kaynak özetidir, count(*) yanlış sayar. Kayıt için sum(kayit_sayisi), nokta için sum(nokta_sayisi), "
                    "bölge için count(DISTINCT bolge_no) kullan.")
        if g == "pazar_fiyati" and "pazar" in k or g in ("kuraklik_aylik", "veri_durumu") and "bolge" in k:
            return "Bu görünümde aynı pazar ya da bölge birçok satırda geçer. count(DISTINCT pazar) ya da count(DISTINCT bolge_no) kullan."
    if "spei3" in s.temiz.sutunlar and "spei12" not in s.temiz.sutunlar and ("12" in k or any(k[i:i + 2] == ["on", "iki"] for i in range(len(k)))):
        return "Soru on iki aylık değeri istiyor, spei3 üç aylıktır. spei12 sütununu kullan."
    if not (istenen and s.temiz.ustu_suzgecli) and {"fiyat", "fiyat_dolar_200l"} & s.temiz.ustu_alinan and s.temiz.gorunumler & {"pazar_fiyati", "su_fiyati"}:
        return (FIYAT_USTU + " alınınca hangi aya ve para birimine ait olduğu kaybolur, eski dönemler de karışır. Satırın kendisini seç, "
                "gerekiyorsa ORDER BY ile LIMIT koy. Dönem sorulmuyorsa pazar_fiyati'nda en_yeni, su_fiyati'nda ceyrek = (SELECT max(ceyrek) FROM hazir.su_fiyati) koşulunu ekle.")
    return ""


FIYAT_USTU = "Fiyat max, min ya da avg ile"


def yer_ipucu(s: Sonuc, k: Kapsam) -> str:
    """Sorulan yeri süzmeyen sorgu başka yerin değerini getirir."""
    eksik = [y for y in k.yerler if yazi(y.ad) not in s.sql]
    return f"Sorulan yer sorguda süzülmemiş, şu koşulu ekle: {' ya da '.join(y.kosul() for y in eksik)}." if eksik else ""


DONEM_SUTUNU = {"pazar_fiyati": "ay", "kuraklik_aylik": "ay", "ilce_kuraklik": "ay", "su_fiyati": "ceyrek"}


def donem_ipucu(s: Sonuc, soru: str) -> str:
    """Soruda yazan yılı hiç geçirmeyen sorgu başka dönemin değerini getirir. Yıllık değişim hazır sütundan okunabilir, ona karışılmaz."""
    from .denetci import donem                  # denetçi vt ve uyari üstünden bağlı, başta alınınca döngü olur
    d, sutun = donem(soru), next((DONEM_SUTUNU[g] for g in s.temiz.gorunumler if g in DONEM_SUTUNU), None)
    if not d or not sutun or d[0][:4] in s.sql or d[1][:4] in s.sql or {"yillik_degisim", "gecen_yil_fiyati"} & set(s.temiz.sutunlar):
        return ""
    return f"Sorulan dönem sorguda süzülmemiş, en_yeni yerine şu koşulu yaz: {sutun} BETWEEN DATE '{d[0]}' AND DATE '{d[1]}'."


def yanlis_tip(satirlar: list[dict], istenen: list[dict]) -> list[dict]:
    """Değeri istenen türden olmayan alanlar: sayı istenirken ürün adı gibi."""
    alanlar = alanlara_indir({"satirlar": satirlar}, istenen)
    return [a for a in istenen if not tipe_uyar(alanlar[a["ad"]], a["tip"])]


def _kullanilmaz(s: Sonuc, soru: str, istenen: list[dict]) -> bool:
    """Başka dönemin değeri ya da istenen türde hiçbir değeri olmayan sonuç."""
    return bool(donem_ipucu(s, soru)) or bool(istenen) and len(yanlis_tip(s.satirlar, istenen)) == len(istenen)


def _kusur(s: Sonuc, soru: str, istenen: list[dict], k: Kapsam) -> tuple[bool, bool, int, bool]:
    """Denenen sorgulardan hangisi daha iyi: önce sorulan yeri, sonra dönemi süzen, sonra eksik ya da yanlış türde alanı az olan, sonra ayrı satırların fiyatını tek sayıya ezmeyen."""
    return bool(yer_ipucu(s, k)), bool(donem_ipucu(s, soru)), len(eksik_alanlar(s.satirlar, istenen)) + len(yanlis_tip(s.satirlar, istenen)), bool(istenen) and FIYAT_USTU in ipucu(s, soru, istenen)


def alan_ipucu(s: Sonuc, istenen: list[dict]) -> str:
    """İstenen alanlara uymayan sorgu: eksik sütun, elle yazılmış değer, tek değer istenirken çok satır."""
    elle = {_sade(a) for a in s.temiz.elle_yazilan()}
    if eksik := eksik_alanlar(s.satirlar, istenen):
        return f"Şu alanların sütunu yok: {', '.join(eksik)}. Her birini AS ile bu adla döndür."
    if yanlis := yanlis_tip(s.satirlar, istenen):
        ornek = f" Fiyat fiyat sütunundadır: fiyat AS {yanlis[0]['ad']}." if "pazar_fiyati" in s.temiz.gorunumler and yanlis[0]["tip"] == "sayı" else ""
        return f"Şu alanlara yanlış sütun verilmiş: {', '.join(a['ad'] + ' ' + a['tip'] + ' olmalı' for a in yanlis)}.{ornek}"
    if yazilan := [a["ad"] for a in istenen if _sade(a["ad"]) in elle]:
        return f"Şu alanlara değer elle yazılmış: {', '.join(yazilan)}. Değeri görünümün sütunundan al."
    tek = [a["ad"] for a in istenen if a["tip"] and a["tip"] != "liste"]
    cok = [ad for ad, v in alanlara_indir({"satirlar": s.satirlar}, istenen).items() if ad in tek and isinstance(v, list)]
    if cok and len(tek) == len(istenen):
        urunler = sorted({str(v) for r in s.satirlar for a, v in r.items() if "urun" in a.lower() and v}, key=len)
        yalin = f" Satırlar ayrı ürünler: {', '.join(urunler[:6])}. Soru türünü söylemiyorsa yalnız yalın adlı olanı al: urun = '{urunler[0]}'." if len(urunler) > 1 else ""
        return f"Sorgu {len(s.satirlar)} satır döndürdü ama {', '.join(cok)} tek değer olmalı. max ya da avg ile birleştirme, sorulan satırı süzgeçle seç.{yalin}"
    return ""


def _listeyi_kisalttigi(soru: str, s: Sonuc) -> bool:
    """LIMIT'i soru istemediyse kısalan liste tam gibi sunulmaz."""
    k = kelimeler(soru)
    return bool(s.toplam) and not (s.temiz.sirali and ({"en", "ilk", "son"} & set(k) or str(s.temiz.sinir) in k))


def _yer_yazisi(k: Kapsam) -> str:
    satir = []
    if k.ulkeler:
        satir.append("ulke = '" + "' ya da '".join(k.ulkeler) + "'")
    for y in k.yerler:
        satir.append(f"{y.ad}: {y.kosul()} ({'pazar_fiyati' if y.sutun == 'pazar' else 'ipc_aclik' if y.sutun in ('alan', 'ust_alan') else 'bolge_ozet ve öteki bölge görünümleri'}, {', '.join(y.ulkeler)})")
    if k.bilinmeyen:
        satir.append(f"Veride bulunamayan ad: {', '.join(k.bilinmeyen)}")
    return "\n  ".join(satir) or "yer adı yok, beş ülkenin hepsi"


def sql_sor(soru: str, konular: list[str], ortam: Ortam, istenen: list[dict] = []) -> AjanSonucu:
    vt, k = ortam.vt, ortam.kapsam or Kapsam()
    satir_siniri = ortam.ayar["sinir"]["satir"]
    talimat = TALIMAT.replace("{sema}", sema_metni(vt, konular))
    girdi = f"TARİH: bugün {olcu_gunu(vt)}\nYER: {_yer_yazisi(k)}\n" + (f"ÜRÜN: urun IN ({', '.join(repr(u) for u in k.urunler)})\n" if k.urunler else "") + (
        "ALANLAR:\n" + "\n".join(f"  {a['ad']}" + (f" ({a['tip']})" if a["tip"] else "") + (f": {a['aciklama']}" if a["aciklama"] else "") for a in istenen) + "\n" if istenen else "") + f"SORU: {soru}"
    if istenen and len(k.urunler) > 1 and "(" not in (yalin := min(k.urunler, key=len)):
        girdi = girdi.replace("\nALANLAR:", f"\n  Soru türünü söylemiyorsa yalnız yalın adlı ürün: urun = {yazi(yalin)}\nALANLAR:", 1)
    gecmis: list[str] = []
    yarim: Sonuc | None = None          # sınırda kesilen sonuç, daha iyisi çıkmazsa "eksik" diye verilir
    bos_sql = idare = None

    def calistir(sql: str) -> Sonuc:
        return vt.calistir(sql, "model", satir_siniri, ortam.olcum.kalan())

    for _ in range(ortam.ayar["sinir"]["sql_tur"]):
        try:
            t = ortam.model.sor("sql_yazar", talimat, girdi + "".join(gecmis[-3:]), SqlTaslak)
        except BicimHatasi:
            gecmis.append("\n\nÖnceki yanıt okunamadı. Daha kısa bir sorgu yaz.")
            continue
        try:
            s = ortam.olcum.arac("sql", calistir, t.sql)
        except (SqlReddi, VtHatasi) as h:
            gecmis.append(f"\n\nŞU SORGU OLMADI:\n{t.sql}\nNEDEN: {h}\nDüzeltip yeniden yaz.")
            continue
        if s.kesildi:
            if yarim is not None and yarim.sql == s.sql:
                break                   # aynı uzun liste: soru gerçekten listenin kendisini istiyor
            yarim = s
            gecmis.append(f"\n\nŞU SORGU {satir_siniri} SATIR SINIRINI AŞTI:\n{t.sql}\nSay, topla ya da ORDER BY ile sıralayıp gerekeni LIMIT ile al.")
            continue
        if _bos(s.satirlar) or istenen and not eksik_alanlar(s.satirlar, istenen) and _bos([alanlara_indir({"satirlar": s.satirlar}, istenen)]):
            if bos_sql == s.sql:
                break                   # aynı boş sonuç iki kez: veride gerçekten yok
            bos_sql = s.sql
            gecmis.append(f"\n\nŞU SORGU BOŞ DÖNDÜ:\n{t.sql}\nSüzgeçleri YER ve TARİH satırlarıyla karşılaştır. Süzgeç doğruysa aynı sorguyu yeniden yaz.")
            continue
        uyari = " ".join(x for x in (yer_ipucu(s, k), donem_ipucu(s, soru), ipucu(s, soru, istenen), alan_ipucu(s, istenen) if istenen else "") if x and x not in "".join(gecmis))
        if uyari and (not istenen or ortam.olcum.kalan() > EN_AZ_SN):
            if idare is None or _kusur(s, soru, istenen, k) <= _kusur(idare, soru, istenen, k):
                idare = s
            gecmis.append(f"\n\nŞU SORGU SORUYA TAM UYMADI:\n{t.sql}\nNEDEN: {uyari}")
            continue
        if idare is not None and _kusur(s, soru, istenen, k) > _kusur(idare, soru, istenen, k):
            s = idare                   # düzeltme alan kaybettirdi ya da fiyatları ezdiyse önceki daha iyi
        if _kullanilmaz(s, soru, istenen):
            idare = s
            break                       # söylendiği halde düzelmedi
        return _sonuc(s, k, ortam, soru)
    if idare is not None and _kullanilmaz(idare, soru, istenen):
        return AjanSonucu(durum="bilmiyorum", aciklama="Bilmiyoruz: sorulan dönemi ve değeri getiren geçerli bir sorgu yazılamadı.")     # başka ayın değeri cevap diye verilmez
    if idare is not None:
        return _sonuc(idare, k, ortam, soru)
    if yarim is not None:
        return _sonuc(yarim, k, ortam, soru)
    if bos_sql:
        return AjanSonucu(durum="bilmiyorum", soylenemez_nedeni="kayıt_yokluğu", sorgular=[Sorgu(no=1, metin=bos_sql, sonuc=[])],
                          aciklama="Bilmiyoruz: veride bu soruya uyan kayıt yok. Kaydın olmaması, sorulan şeyin olmadığı anlamına gelmez.")
    return AjanSonucu(durum="bilmiyorum", aciklama="Bilmiyoruz: bu soru için geçerli bir sorgu yazılamadı.")


def _sonuc(s: Sonuc, k: Kapsam, ortam: Ortam, soru: str) -> AjanSonucu:
    sinir = ortam.ayar["sinir"]["satir"]
    eksik = ""
    if s.kesildi:
        eksik = f"Sonuç {sinir} satırda kesildi, liste tam değil" + (f", koşula uyan toplam {s.toplam} satır var." if s.toplam else ".")
    elif _listeyi_kisalttigi(soru, s):
        eksik = f"Sorgu yalnız {len(s.satirlar)} satır aldı, koşula uyan toplam {s.toplam} satır var."
    elle = s.temiz.elle_yazilan()           # modelin elle yazdığı değer alan sayılmaz
    satirlar = [{a: v for a, v in r.items() if a not in elle} for r in s.satirlar] if elle else s.satirlar
    return AjanSonucu(durum="tamam", eksik=eksik, kesildi=s.kesildi, kaynaklar=kaynaklari_bul(ortam.vt, s, k),
                      sorgular=[Sorgu(no=1, metin=s.sql, sonuc={"not": eksik, "satirlar": s.satirlar} if eksik else s.satirlar)],
                      alanlar=dict(satirlar[0]) if len(satirlar) == 1 and not eksik else {"satirlar": satirlar, **({"eksik": eksik} if eksik else {})})


def dugum(d: Durum, ortam: Ortam) -> dict:
    return {"sonuc": sql_sor(d["soru"], d["konular"], ortam, d.get("alanlar") or []).model_dump()}
