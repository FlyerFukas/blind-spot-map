"""İnsan onayı. "hayır" bir mesaj değil kilittir: deftere yazılır, cevap durumdan silinir, kapi.yayinla deftere bakar."""
from langgraph.types import interrupt

from . import kapi
from .durum import Durum, Ortam


def onayla(d: Durum, ortam: Ortam) -> dict:
    yanit = interrupt({"soru": d["soru"], "cevap": d["cevap"], "elestiri": d.get("elestiri", "")})
    karar = "evet" if isinstance(yanit, str) and yanit.strip().lower() == "evet" else "hayır"      # açık "evet" dışında her şey hayırdır
    kapi.karar_yaz(d["kosu"], karar, d["cevap"])
    if karar == "evet":
        return {"onay": karar}
    return {"onay": karar, "cevap": None, "taslak": "", "elestiri": "", "sonuc": {}, "yayinlandi": False}


def yayin(d: Durum, ortam: Ortam) -> dict:
    kapi.yayinla(d["kosu"], d["cevap"])
    return {"yayinlandi": True}
