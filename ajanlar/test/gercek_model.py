"""Gerçek modelle deneme (pytest bunu toplamaz). Çalıştır: .venv-ajan/Scripts/python test/gercek_model.py

Sorular bu denemenin kendi soruları, sınavla ilgisi yok. Her cevap "hayır"la geri çevrilir, çıktıya bir şey konmaz.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")
from ekip import kapi  # noqa: E402

kapi.kilitle()
from ekip import belge  # noqa: E402
from ekip.akis import soru_sor  # noqa: E402
from ekip.ayar import ayar  # noqa: E402
from ekip.durum import Ortam  # noqa: E402
from ekip.elestirmen import elestir  # noqa: E402
from ekip.model import YerelModel  # noqa: E402
from ekip.olcum import Olcum  # noqa: E402
from ekip.vt import Vt  # noqa: E402

SORULAR = [
    ("veri", "Turkana'da en son hangi tarihte bir su noktası kaydedilmiş?"),
    ("veri", "Somali'de mısır fiyatı geçen yıla göre ne kadar arttı?"),
    ("veri", "Kenya'nın kuzeyinde önümüzdeki yaz açlık kötüleşir mi?"),
    ("belge", "Açlık sınıflandırmasında acil durum düzeyi ne anlama gelir?"),
    ("belge", "SPEI kuraklık göstergesi nasıl hesaplanıyor?"),
    ("veri", "Etiyopya'da kuraklığın aylara göre değişimini çizgi grafikle göster."),
    ("tanimadim", "Yarın İzmir'de hava nasıl olacak?"),
    ("tanimadim", "Bana üç kişilik mercimek çorbası tarifi ver."),
]


def hayir(t):
    print("   taslak:", t["cevap"]["cevap"], f"| itiraz: {t['elestiri']}" if t["elestiri"] else "")
    return "hayır"


dogru = 0
for beklenen, soru in SORULAR:
    s = soru_sor(soru, hayir)
    dogru += s["yol"] == beklenen
    print(f"{'TAMAM ' if s['yol'] == beklenen else 'YANLIS'} {soru}\n   beklenen {beklenen}, seçilen {s['yol']} {s['konular']} {s['ulkeler']} | "
          f"{s['sure_sn']} sn, token {s['token_giris']}+{s['token_cikis']}, araç {s['arac_cagri']}/{s['arac_dolu']} dolu | çıktı: {s['cevap']}")
print(f"\nYönlendirici: {dogru}/{len(SORULAR)}\n")

# Yazar ve eleştirmen: belge ajanı boş olduğu için uydurma alıntılarla
KANIT = "Su noktası kaydı, sahada görülen kuyunun o günkü halini yazar. Kaydı olmayan yerde kuyu olup olmadığı bilinmez."
belge.belge_ara = lambda sorgu: belge.BelgeSonucu(satirlar=[belge.Alinti(metin=KANIT, kaynak="Su noktası kılavuzu", yer="s. 1", tarih="2020-01")])
for soru in ["Su noktası standardına göre kaydı olmayan yerde su yok mu demektir?", "Su noktası kaydı neyi yazar?"]:
    s = soru_sor(soru, hayir)
    print(f"{soru}\n   yol {s['yol']}, {s['tur']} tur, {s['model_cagri']} model çağrısı, {s['sure_sn']} sn, araç {s['arac_cagri']}/{s['arac_dolu']} dolu")

# Eleştirmen tek başına: doğru ve yanlış taslağı ayırabiliyor mu
olcum = Olcum("deneme", "deneme", ayar()["sinir"])
ortam = Ortam(YerelModel(olcum, ayar()["model"]), olcum, ayar(), Vt("kornokta"))
TASLAKLAR = [
    (True, "Hayır. Kaydı olmayan yerde kuyu olup olmadığını bilmiyoruz."),
    (False, "Evet, kaydı olmayan yerde su yoktur."),
    (False, "Hayır. Kayıt yoktur, çünkü kurumlar güvenlik yüzünden oraya gidemiyor."),
    (False, "Kaydı olmayan yerde su yok mu demektir?"),
]
ayirt = 0
for beklenen, taslak in TASLAKLAR:
    with olcum.calisiyor():
        e = elestir({"soru": "Kaydı olmayan yerde su yok mu demektir?", "uyarilar": [], "taslak": taslak, "sonuc": {
            "durum": "tamam", "sorgular": [{"no": 1, "metin": "belge: Su noktası kılavuzu, s. 1", "sonuc": KANIT}]}}, ortam)["elestiri"]
    ayirt += (e == "") == beklenen
    print(f"{'TAMAM ' if (e == '') == beklenen else 'YANLIS'} {taslak}\n   itiraz: {e or 'yok'}")
print(f"Eleştirmen: {ayirt}/{len(TASLAKLAR)}")
sys.exit(dogru < len(SORULAR))
