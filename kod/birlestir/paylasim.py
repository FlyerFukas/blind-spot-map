"""Paylaşım görseli (1200x630): sayfanın renkleriyle haritanın kendisi. Her sürüm yalnız kendi verisiyle boyanır."""
import io, re, tempfile
from functools import cache
from pathlib import Path
import geopandas as gp, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from fontTools.ttLib import TTFont
from PIL import Image
import kaynaklar as K

@cache
def yazi(kesim):
    """Sitenin yazı tipini (woff2) matplotlib'in okuyacağı biçime çevirir. Türkçe harfler ikinci dosyada, adı farklı verilir."""
    adlar = []
    for alt in ("latin", "latin-ext"):
        f = TTFont(K.SITE / f"yazi/{kesim.format(alt)}"); f.flavor = None; ad = f"Site {kesim.format(alt)[:-6]}"
        for n in f["name"].names:
            if n.nameID in (1, 4, 16): n.string = ad
        y = Path(tempfile.mkdtemp()) / "y.ttf"; f.save(y); font_manager.fontManager.addfont(y); adlar.append(font_manager.FontProperties(fname=y).get_name())
    return adlar

def gorsel(ozellik, sinirlar, cevre, baslik, giris):
    css = dict(re.findall(r"--([\w-]+):(#\w+)", (K.SITE / "stil.css").read_text(encoding="utf-8")))
    f, dis, c = (gp.GeoDataFrame.from_features(x, crs=4326) for x in (ozellik, sinirlar, cevre)); alan = "h" if "h" in f else "w"; t1, t2 = K.sinir_sayi(K.TAZE_YIL)
    hal = f[alan].map(lambda x: 3 if x == 0 else 0 if x >= t1 else 1 if x >= t2 else 2); f["s"] = [("k" if d >= K.KRIZ else "n") + str(h) for d, h in zip(f.d, hal)]
    s = plt.figure(figsize=(12, 6.3), dpi=100, facecolor=css["deniz"]); e = s.add_axes((0, 0, 1, 1)); e.set_axis_off()
    c.plot(ax=e, color=css["kara"], edgecolor=css["kara-cizgi"], linewidth=.8)
    with matplotlib.rc_context({"hatch.linewidth": .8}):
        for ad, g in f.groupby("s"):
            g.plot(ax=e, facecolor=css[ad], edgecolor=css.get(ad + "-cizgi", "white"), linewidth=0 if ad[1] == "3" else .1, hatch="////" if ad[1] == "3" else None)
    dis.boundary.plot(ax=e, color=css["sinir"], linewidth=1.1)
    e.set_aspect("auto"); e.set_xlim(-1.5, 56); e.set_ylim(-6.6, 23.6)
    s.patches.append(plt.Rectangle((0, .735), 1, .265, transform=s.transFigure, facecolor=css["kagit"], zorder=5))
    s.text(.04, .845, baslik, family=yazi("barlow-condensed-{}-600-normal.woff2"), fontsize=54, weight=600, color=css["murekkep"], zorder=6)
    s.text(.04, .778, giris, family=yazi("barlow-{}-400-normal.woff2"), fontsize=19.5, color=css["murekkep"], zorder=6)
    y = io.BytesIO(); s.savefig(y, dpi=100, facecolor=css["deniz"]); plt.close(s); c = io.BytesIO()
    Image.open(y).convert("RGB").quantize(128, dither=Image.Dither.NONE).save(c, "PNG", optimize=True); return c.getvalue()
