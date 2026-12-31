"""Grafik: yönlendirici, veri denetçisi (her soruda), SQL (ardından cevap denetimi) ya da belge, yazar, eleştirmen (en çok 2 tur), onay, yayın."""
import uuid
from functools import partial
from typing import Callable

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from . import belge, denetci, elestirmen, onay, sql, uyari, yazar, yonlendirici
from .ayar import ayar
from .durum import Durum, Ortam
from .model import Model, YerelModel
from .olcum import Olcum
from .vt import Vt

YOLLAR = {"veri": "sql_ajani", "belge": "belge_ajani", "tanimadim": "tanimadim", "soylenemez": "soylenemez"}
ADIM_SINIRI = 20        # tur sayacı bozulsa bile grafik burada durur


def akis_kur(ortam: Ortam, bellek, onayli: bool = True) -> object:
    """onayli=False toplu çıkış içindir: onay ve yayın düğümleri akışa hiç konmaz, cevap yalnız geri döner."""
    def dugum(islev, d: Durum) -> dict:
        ortam.olcum.kalan()         # süre dolduysa sıradaki adım başlamaz
        return islev(d, ortam)

    g = StateGraph(Durum)
    for ad, islev in {
        "yonlendirici": yonlendirici.yonlendir, "veri_denetcisi": denetci.dugum, "sql_ajani": sql.dugum, "belge_ajani": belge.dugum,
        "soylenemez": denetci.soylenemez, "cevap_denetimi": uyari.dugum, "tanimadim": yonlendirici.tanimadim, "yazar": yazar.yaz, "elestirmen": elestirmen.elestir,
        "cevapla": yazar.cevapla, **({"onay": onay.onayla, "yayin": onay.yayin} if onayli else {}),
    }.items():
        g.add_node(ad, partial(dugum, islev))
    g.add_edge(START, "yonlendirici")
    g.add_edge("yonlendirici", "veri_denetcisi")
    g.add_conditional_edges("veri_denetcisi", lambda d: "soylenemez" if d["yol"] == "veri" and d["soylenemez"] else d["yol"], YOLLAR)
    for ad in YOLLAR.values():
        g.add_edge(ad, "cevap_denetimi" if ad in ("sql_ajani", "soylenemez") else "yazar")
    g.add_edge("cevap_denetimi", "yazar")
    g.add_conditional_edges("yazar", lambda d: "elestirmen" if d["sonuc"]["durum"] == "tamam" and not d["sonuc"]["kesildi"] else "cevapla", ["elestirmen", "cevapla"])
    g.add_conditional_edges("elestirmen", lambda d: elestirmen.sonraki(d, ortam), ["yazar", "cevapla"])
    if not onayli:
        g.add_edge("cevapla", END)
        return g.compile(checkpointer=bellek)
    g.add_edge("cevapla", "onay")
    g.add_conditional_edges("onay", lambda d: "yayin" if d["onay"] == "evet" else END, ["yayin", END])
    g.add_edge("yayin", END)
    return g.compile(checkpointer=bellek)


def soru_sor(soru: str, onay_iste: Callable[[dict], str] | None, no: str | None = None, model: Callable[[Olcum], Model] | None = None,
             vt_adi: str | None = None, vt: Vt | None = None, alanlar: list[dict] | None = None) -> dict:
    """Bir soruyu baştan sona yürütür. onay_iste taslağı alır, insanın yanıtını döner.

    Dönen sözlükte cevap yalnız "evet" denmişse vardır. Hata olsa da ölçüm kaydı yazılır.
    alanlar verilirse (bicim.Alan sözlükleri) cevabın "alanlar" bölümü tam olarak bu adları taşır.
    onay_iste None ise (yalnız toplu.py) onay ve yayın adımları akışta yoktur: taslak döner, hiçbir yere konmaz.
    """
    a = ayar()
    soru = soru.strip()
    if not soru or len(soru) > a["sinir"]["soru_harf"]:
        raise ValueError(f"Soru boş ya da {a['sinir']['soru_harf']} harften uzun")
    kosu, onayli = uuid.uuid4().hex[:12], onay_iste is not None
    olcum = Olcum(kosu, soru, a["sinir"])
    vt = vt or Vt(vt_adi or a["veritabani"]["ad"], kosu, a["veritabani"]["sorgu_sn"])
    ortam = Ortam(model(olcum) if model else YerelModel(olcum, a["model"]), olcum, a, vt)
    bellek = InMemorySaver()
    g = akis_kur(ortam, bellek, onayli)
    ayarlar = {"configurable": {"thread_id": kosu}, "recursion_limit": ADIM_SINIRI}
    hata, d = None, {}
    try:
        with olcum.calisiyor():
            d = g.invoke({"no": no or kosu, "kosu": kosu, "soru": soru, "alanlar": alanlar or [], "tur": 0}, ayarlar)
        if onayli:
            yanit = onay_iste(d["__interrupt__"][0].value)
            with olcum.calisiyor():
                d = g.invoke(Command(resume=yanit if isinstance(yanit, str) else "hayır"), ayarlar)
    except BaseException as h:
        hata = f"{type(h).__name__}: {h}"
        raise
    finally:
        vt.kapat()
        son = d if hata is None else g.get_state(ayarlar).values
        olcum.kaydet(no=no or kosu, vt=vt.ad, yol=son.get("yol"), konular=son.get("konular"), ulkeler=son.get("ulkeler"),
                     denetlendi=son.get("denetlendi", False), elestirmen_tur=son.get("tur", 0), karar=(son.get("cevap") or {}).get("karar"),
                     onay=son.get("onay") if onayli else "sorulmadı", yayinlandi=son.get("yayinlandi", False), hata=hata)
        bellek.delete_thread(kosu)          # reddedilen taslak bellekte de kalmaz
    return {"no": no or kosu, "kosu": kosu, "yol": d["yol"], "konular": d["konular"], "ulkeler": d["ulkeler"], "yol_nedeni": d["yol_nedeni"],
            "tur": d["tur"], "onay": d.get("onay", "sorulmadı"), "yayinlandi": d.get("yayinlandi", False), "cevap": d["cevap"],
            "elestiri": d.get("elestiri", ""), **olcum.ozet()}
