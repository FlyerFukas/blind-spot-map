"""Sınırları küçültür. Komşu bölgeler aynı çizgiyi paylaştığı için arada boşluk ya da bindirme kalmaz."""
import json
import geopandas as gp, numpy as np, shapely
import kaynaklar as K

def kucult(f, tolerans):
    """1) bütün sınırları tek çizgi ağına çevir, 2) ağdan yüzleri kur, 3) yüzleri bölgelere dağıt, 4) ağı birlikte sadeleştir."""
    g = shapely.make_valid(f.geometry.values)
    ag = shapely.unary_union(shapely.boundary(g), grid_size=1e-6)
    yuz = shapely.get_parts(shapely.polygonize([ag]))
    agac = shapely.STRtree(g); ic = shapely.point_on_surface(yuz)
    yi, bi = agac.query(ic, predicate="intersects"); sahip = np.full(len(yuz), -1); sahip[yi] = bi
    # Hiçbir bölgeye düşmeyen kıymık (komşu çizgilerin tutmadığı yer) dokunduğu bölgeye verilir. Göller büyük, boş kalır.
    for i in np.where((sahip < 0) & (shapely.area(yuz) < 2e-4))[0]:
        k = agac.query(yuz[i], predicate="intersects")
        if len(k): sahip[i] = k[np.argmax(shapely.length(shapely.intersection(shapely.boundary(yuz[i]), g[k])))]
    ortu = np.array([shapely.coverage_union_all(yuz[sahip == i]) for i in range(len(g))])
    if not shapely.coverage_is_valid(ortu): raise SystemExit("sınır ağı kurulamadı")
    ince = shapely.coverage_simplify(ortu, tolerans)
    if shapely.is_empty(ince).any(): raise SystemExit("sadeleştirmede bölge kayboldu")
    return ince, shapely.coverage_union_all(ince)

def geo(g, hane=4):
    """GeoJSON geometrisi. Paylaşılan köşeler aynı sayıya yuvarlandığı için komşuluk bozulmaz."""
    def yuvarla(c):
        if isinstance(c[0], (int, float)): return [round(c[0], hane), round(c[1], hane)]
        c = [yuvarla(x) for x in c]
        return [x for i, x in enumerate(c) if i == 0 or x != c[i - 1]] if isinstance(c[0][0], float) else c
    m = shapely.geometry.mapping(g); return dict(type=m["type"], coordinates=yuvarla(m["coordinates"]))

def cevre():
    """Kapsam dışı ülkeler: TopoJSON'dan bölgemizi çevreleyen kısım. Beş ülkenin zemini de içinde, sınır çizgisi değil."""
    t = json.load(open(K.CEVRE, encoding="utf-8")); (sx, sy), (tx, ty) = t["transform"]["scale"], t["transform"]["translate"]
    yay = []
    for a in t["arcs"]: c = np.cumsum(np.array(a), axis=0); yay.append(np.c_[c[:, 0] * sx + tx, c[:, 1] * sy + ty])
    halka = lambda ar: np.concatenate([(yay[i] if i >= 0 else yay[~i][::-1])[0 if n == 0 else 1:] for n, i in enumerate(ar)])
    cokgen = lambda p: shapely.Polygon(halka(p[0]), [halka(h) for h in p[1:]])
    pencere = shapely.box(-26, -37, 66, 40); cikti = []
    ic = {"Kenya", "Ethiopia", "Somalia", "Somaliland", "Uganda", "Nigeria"}
    for u in t["objects"]["countries"]["geometries"]:
        if u["type"] not in ("Polygon", "MultiPolygon"): continue
        p = [cokgen(x) for x in ([u["arcs"]] if u["type"] == "Polygon" else u["arcs"])]
        p = [x for x in p if shapely.is_valid(x) and shapely.intersects(x, pencere)]
        if p: cikti.append(dict(type="Feature", properties=dict(k=int(u["properties"]["name"] in ic)), geometry=geo(shapely.MultiPolygon(p), 2)))
    return dict(type="FeatureCollection", features=cikti)
