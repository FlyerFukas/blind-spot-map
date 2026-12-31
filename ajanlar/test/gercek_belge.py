"""Belge ajanını gerçek modellerle dener (pytest bunu toplamaz). Çalıştır: .venv-ajan/Scripts/python test/gercek_belge.py

Sorular bu denemenin kendi soruları, sınavla ilgisi yok. Bölüm yerine None yazan soruda beklenen "bilmiyorum".
Her cevap "hayır"la geri çevrilir, çıktıya bir şey konmaz.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")
from ekip import kapi  # noqa: E402

kapi.kilitle()
from ekip.akis import soru_sor  # noqa: E402

# soru, cevabın geldiği bölümün başlığından bir parça, cevapta geçmesi gereken kelimelerden biri
SORULAR = [
    ("Temel su hizmeti sayılması için su almaya gidiş dönüş en çok kaç dakika sürmeli?", "drinking water", "30"),
    ("Temel su hizmeti ile sınırlı su hizmeti arasındaki fark nedir?", "drinking water", "30"),
    ("Güvenli yönetilen içme suyu hizmeti ne demek?", "drinking water", "gerektiğinde|istendiğinde|ihtiyaç"),
    ("Korumasız kuyudan alınan su hangi hizmet basamağına girer?", "ladder", "gelişmemiş|iyileştirilmemiş|geliştirilmemiş|unimproved"),
    ("Suyun gerektiğinde var sayılması için günde en az kaç saat akması gerekir?", "", "12"),
    ("Açlık sınıflandırmasında 4. düzey ne anlama gelir?", "phase description", "acil"),
    ("Bir bölgenin kıtlık sayılması için hanelerin yüzde kaçı 5. düzeyde olmalı?", "Famine", "20"),
    ("Tarımsal kuraklık ile meteorolojik kuraklık arasındaki fark nedir?", "types of drought", "yağış"),
    ("Hidrolojik kuraklık nedir?", "types of drought", "yüzey"),
    ("Palmer kuraklık endeksi neyi ölçer?", "Palmer", "kuru"),
    ("Faz 3 ne demek?", "phase description", "kriz"),
    # belgelerde yok, ilk beşi konuya çok yakın
    ("JMP'ye göre kişi başına günde en az kaç litre su gerekir?", None, ""),
    ("Hidrolojik kuraklık ortalama kaç ay sürer?", None, ""),
    ("Tarımsal kuraklık en sık hangi ülkelerde görülür?", None, ""),
    ("Açlıkta 4. düzeydeki hanelere yardımı hangi kurum dağıtır?", None, ""),
    ("İçme suyunda izin verilen arsenik miktarı kaç mikrogramdır?", None, ""),
    ("SPEI kuraklık göstergesi nasıl hesaplanıyor?", None, ""),
    ("Faz 7 ne demek?", None, ""),
    ("Kuyu kaç metre derin olmalı?", None, ""),
    ("WPdx veri standardında zorunlu alanlar hangileridir?", None, ""),
]


def hayir(t):
    c = t["cevap"]
    yerler.extend(q["metin"] for q in c["sorgular"])
    print(f"   {c['karar']}: {c['cevap']}" + "".join(f"\n   {q['metin']} >> {q['sonuc']}" for q in c["sorgular"]) + (f"\n   itiraz: {t['elestiri']}" if t["elestiri"] else ""))
    kararlar.append(c["karar"])
    metin.append(c["cevap"])
    return "hayır"


dogru = 0
for soru, beklenen, kelime in SORULAR:
    yerler, kararlar, metin = [], [], []
    print(f"\n{soru}")
    s = soru_sor(soru, hayir)
    if beklenen is None:            # yönlendirici soruyu tanımazsa da cevap uydurulmamış olur, yol ayrıca yazılıyor
        tamam = kararlar == ["söylenemez"] and not yerler
    else:
        tamam = kararlar == ["cevaplandı"] and any(beklenen in y for y in yerler) and any(k in metin[0].replace("İ", "i").lower() for k in kelime.split("|"))
    dogru += tamam
    print(f"   {'TAMAM' if tamam else 'YANLIS'} | yol {s['yol']}, {s['tur']} tur, {s['model_cagri']} model çağrısı, {s['sure_sn']} sn, token {s['token_giris']}+{s['token_cikis']}")
print(f"\n{dogru}/{len(SORULAR)}")
sys.exit(dogru < len(SORULAR))
