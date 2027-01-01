"""Bölge karnesi: sabit şema (kurs Lab 15) ve ham dosyalardan hesabı. Eşleme isimle değil konumla yapılır."""
import sys
from datetime import date
from typing import Literal, Optional, Union
import geopandas as gp, pandas as pd
from pydantic import BaseModel, ConfigDict, Field, model_validator
import kaynaklar as K
sys.path.insert(0, str(K.KOK / "kod/temizle")); import kuraklik as Q, nufus as N   # bölge başına kuraklık ve nüfus
if K.B: import bekleyen_su   # yayın izni olmayan kaynakların okunması, açık depoda yoktur

GUN = pd.Timestamp(K.OLCU_GUNU)
once = lambda yil: GUN - pd.DateOffset(years=yil)
Hal = Literal["taze", "eski", "cok_eski", "yok", "tarihsiz"]

class Sabit(BaseModel): model_config = ConfigDict(extra="forbid")

class Aclik(Sabit):
    duzey: int = Field(ge=1, le=5)
    baslangic: date
    bitis: date
    yardim_dahil: bool          # düzey, dağıtılan yardım hesaba katılarak mı verilmiş

class SuKaynagi(Sabit):
    kayit: int = Field(ge=0)
    en_yeni: Optional[date]     # kayıt yoksa ya da hiçbirinin geçerli tarihi yoksa boş
    kurum: Optional[int]        # kaynak kurum adını yazmıyorsa boş
    kuyu: Optional[int] = None  # yalnız aynı noktaya yeniden yeniden bakan izleme kaynağında dolu
    hal: Hal

    @model_validator(mode="after")
    def tutarli(self):
        if (self.kayit == 0) != (self.hal == "yok"): raise ValueError("kayıt sayısı ile hal çelişiyor")
        if (self.en_yeni is None) != (self.hal in ("yok", "tarihsiz")): raise ValueError("tarih ile hal çelişiyor")
        if self.en_yeni and self.en_yeni > GUN.date(): raise ValueError("gelecek tarih")
        return self

class SinirOtesi(Sabit):
    kuyu: int = Field(ge=1)     # komşu ülkenin listesinde kayıtlı, konumu bu bölgeye düşen izleme kuyusu. Sayıma girmez
    en_yeni: date

class Karne(Sabit):
    no: str
    ulke: str
    ad: str
    ust: str                    # ilçenin bağlı olduğu yerler, "Turkana" ya da "West Gujii, Oromia"
    kusak: Optional[str]        # geçim bölgesi, Etiyopya'da yok
    nufus: Optional[int] = Field(ge=0)   # bölgede yaşayan kişi, tahmin (yılı K.NUFUS_YIL). Boşsa bilinmiyor, 0 ise ızgarada yaşayan görünmüyor
    nufus_guvensiz: Optional[Literal[True]] = None   # yalnız doğruysa yazılır: bölge çok küçük, nüfus tahmini güvenilir değil
    kurak: Optional[float] = None   # SPEI-12, son 12 ay: eksi kurak, artı yağışlı. Ürün kaybını ölçmez
    aclik: Aclik
    su: dict[Literal[tuple(K.SU)], SuKaynagi]
    hal_wpdx: Hal
    hal_hepsi: Optional[Hal]    # yalnız WPdx giren sürümde boş
    taze_yalniz_toplu: Optional[bool] = None    # yalnız doğruysa yazılır: toplu görünen kayıtlar çıkınca bölge taze kalmıyor
    tek_en_yeni: Optional[Union[date, Literal["yok"]]] = None   # toplu görünenler çıkınca en yeni tarih, yalnız fark ediyorsa
    sinir_otesi: Optional[SinirOtesi] = None

def hal(kayit, t) -> Hal:
    if not kayit: return "yok"
    if pd.isna(t): return "tarihsiz"
    return "taze" if t >= once(K.TAZE_YIL) else "eski" if t >= once(K.ESKI_YIL) else "cok_eski"

def bolgeler(u):
    """En yeni gözlem (CS). Kamplar nokta olarak geliyor, bölge değil: dışarıda kalır. 88, 99, boş düzey atılır."""
    f = gp.read_file(K.aclik(u)).set_crs(4326, allow_override=True)
    f = f[f.geometry.notna() & (f.scenario == "CS") & f.unit_type.str.startswith("fsc") & f.value.isin([1, 2, 3, 4, 5])]
    return f[f.reporting_date == f.reporting_date.max()].drop_duplicates("fnid").reset_index(drop=True)

SUTUN = dict(wpdx=["lat_deg", "lon_deg", "report_date", "source"]) | (bekleyen_su.SUTUN if K.B else {})

def noktalar(kaynak, u):
    """Her kaynağı aynı biçime getirir: konum, t (geçerli tarih ya da boş), kurum, kuyu, toplu."""
    yol = K.SU[kaynak][u]
    d = pd.read_csv(yol, encoding="utf-8-sig", encoding_errors="replace", low_memory=False, usecols=lambda s: s in SUTUN[kaynak])
    kurum = kuyu = None; toplu = False
    if kaynak == "wpdx": x, y, t, kurum = d.lon_deg, d.lat_deg, pd.to_datetime(d.report_date), d.source
    else: x, y, t, kurum, kuyu, toplu = bekleyen_su.oku(kaynak, d)
    g = gp.GeoDataFrame(dict(t=t.mask(t > GUN), kurum=kurum, kuyu=kuyu, toplu=toplu), index=d.index, geometry=gp.points_from_xy(x, y), crs=4326)
    return g[~g.geometry.is_empty]

def yer(u, tam, ad):
    """FEWS adı "kuşak, ilçe, il, ülke" sırasında. Kuşak adında da virgül olabildiği için ad alanı kesilip atılır."""
    assert tam.startswith(ad + ", "), tam
    k = tam[len(ad) + 2:].split(", ")[:-1]; sade = lambda s: s.replace(" – ", ", ").replace("–", "-").replace("—", "-")
    if u == "ETH": return sade(ad), sade(", ".join(k)), None
    return sade(k[0]), sade(", ".join(k[1:])), sade(ad)

def sinir_otesi(u, f, kaynaklar):
    """Komşu ülkenin izleme kuyularından konumu bu ülkenin bölgesine düşenler: bölge -> SinirOtesi."""
    g = pd.concat([noktalar(k, b).sjoin(f[["fnid", "geometry"]], predicate="within") for k in kaynaklar for b in K.SU[k] if b != u] or [pd.DataFrame(columns=["fnid", "kuyu", "t"])])
    return {no: SinirOtesi(kuyu=x.kuyu.nunique(), en_yeni=x.t.max().date()) for no, x in g.groupby("fnid")}

def ulke_karneleri(u, izinli=tuple(K.SU), f=None):
    """izinli: bu sürüme giren su kaynakları. Ötekilerin dosyası hiç açılmaz."""
    f = bolgeler(u) if f is None else f; ozet = {"wpdx": pd.DataFrame()}; en_yeni = {}; izleme = [k for k in K.IZLEME if k in izinli]; otesi = sinir_otesi(u, f, izleme) if izleme else {}   # WPdx her karnede durur, dosyası olmayan ülkede "yok" yazar
    for kaynak, dosyalar in K.SU.items():
        if u not in dosyalar or kaynak not in izinli: continue
        n = noktalar(kaynak, u); en_yeni[kaynak] = n.t.max()
        j = n.sjoin(f[["fnid", "geometry"]], predicate="within"); g = j.groupby("fnid")
        ozet[kaynak] = pd.DataFrame(dict(kayit=g.size(), t=g.t.max(), kurum=g.kurum.nunique(), kuyu=g.kuyu.nunique(), tek=j[~j.toplu].groupby("fnid").t.max()))
    cikti = []; kurak = Q.oku(u); assert set(kurak) == set(f.fnid), f"{u}: kuraklık tablosu ile bölgeler ayrı"; nufus = N.oku(u); assert set(nufus) == set(f.fnid), f"{u}: nüfus tablosu ile bölgeler ayrı"
    for r in f.itertuples():
        su = {}
        for kaynak, o in ozet.items():
            v = o.loc[r.fnid] if r.fnid in o.index else None
            kayit, t = (int(v.kayit), v.t) if v is not None else (0, pd.NaT)
            su[kaynak] = SuKaynagi(kayit=kayit, en_yeni=None if pd.isna(t) else t.date(), hal=hal(kayit, t),
                                   kurum=None if kaynak in K.KURUMSUZ else int(v.kurum) if kayit else 0,
                                   kuyu=int(v.kuyu) if kaynak in K.IZLEME and kayit else None)
        t = pd.to_datetime(pd.Series([s.en_yeni for s in su.values()])).max(); tek = pd.to_datetime(pd.Series([o.tek.get(r.fnid) for o in ozet.values() if len(o)], dtype="datetime64[ns]")).max()
        taze = lambda x: not pd.isna(x) and x >= once(K.TAZE_YIL)
        ad, ust, kusak = yer(u, r.geographic_unit_full_name, r.geographic_unit_name)
        bos = lambda x: None if pd.isna(x) else x.date()
        cikti.append(Karne(no=r.fnid, ulke=u, ad=ad, ust=ust, kusak=kusak, nufus=nufus[r.fnid][0], nufus_guvensiz=nufus[r.fnid][1] or None, kurak=None if u in K.KURAK_HARIC else kurak[r.fnid][0], su=su, taze_yalniz_toplu=True if taze(t) and not taze(tek) else None, tek_en_yeni=None if bos(tek) == bos(t) else bos(tek) or "yok", sinir_otesi=otesi.get(r.fnid), hal_wpdx=su["wpdx"].hal, hal_hepsi=hal(sum(s.kayit for s in su.values()), t) if len(izinli) > 1 else None,
                           aclik=Aclik(duzey=int(r.value), baslangic=r.projection_start.date(), bitis=r.projection_end.date(), yardim_dahil=bool(r.is_allowing_for_assistance))))
    return f, cikti, en_yeni
