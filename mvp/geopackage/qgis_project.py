"""Step 6: a QGIS project over the GeoPackage, so it opens ready to read. Run with QGIS's own Python:

    <QGIS python> qgis_project.py circuits/<circuit>.toml

Layers are grouped (checks, circuit, reference drawing, each source, rasters) and styled by what kind
of layer they are. It writes <circuit>_<year>.qgz beside the GeoPackage. QGIS is the viewer: nothing
here draws anything itself.
"""
import pathlib, sqlite3, sys, tomllib
from qgis.core import (QgsApplication, QgsProject, QgsVectorLayer, QgsRasterLayer, QgsCoordinateReferenceSystem,
                       QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol, QgsSingleSymbolRenderer, QgsCategorizedSymbolRenderer,
                       QgsRendererCategory, QgsPalLayerSettings, QgsVectorLayerSimpleLabeling, QgsTextFormat, QgsTextBufferSettings,
                       QgsReferencedRectangle, QgsRectangle, QgsWkbTypes)
from qgis.PyQt.QtGui import QColor, QFont

HERE = pathlib.Path(__file__).resolve().parent
cfg = tomllib.loads(pathlib.Path(sys.argv[1]).read_text())
C = cfg["circuit"]
D = HERE.parent / "data" / "geopackage" / C["id"]
GPKG = D / f"{C['id']}_{C['layout_year']}.gpkg"

FILL = lambda fill, line, w=0.4, style="solid": QgsFillSymbol.createSimple({"color": fill, "outline_color": line, "outline_width": str(w), "style": style if fill != "none" else "no", "outline_style": "solid"})
LINE = lambda col, w=0.5, style="solid": QgsLineSymbol.createSimple({"color": col, "width": str(w), "line_style": style})
DOT = lambda col, size=1.6: QgsMarkerSymbol.createSimple({"color": col, "size": str(size), "outline_color": "0,0,0,120", "outline_width": "0.1"})

# (layer name or prefix, group, shown at start, symbol or (field, {value-prefix: symbol}))
STYLE = [
    ("check_overlaps", "Checks", True, ("class", {"to review": FILL("255,0,0,150", "255,0,0", 0.8)})),
    ("centreline", "Circuit (derived, pilot)", True, LINE("255,0,255", 0.5, "dash")),
    ("track_edges_smoothed", "Circuit (derived, pilot)", True, LINE("255,255,255", 1.0)),
    ("barriers", "Circuit (derived, pilot)", False, ("permanence", {"permanent": LINE("255,255,255", 0.7), "temporary": LINE("255,140,0", 0.7)})),
    ("paint", "Circuit (derived, pilot)", True, ("guess", {"kerb": FILL("255,235,0,200", "255,235,0", 0.5)})),
    ("covered", "Circuit (derived, pilot)", True, FILL("none", "200,80,255", 0.7)),
    ("runoff_candidates", "Circuit (derived, pilot)", False, FILL("255,255,0,50", "255,255,0", 0.4, "b_diagonal")),
    ("track_edges", "Circuit (derived, pilot)", False, ("bounded_by", {"standing": LINE("255,140,0", 0.5), "search limit": LINE("255,0,0", 0.9), "ground not seen": LINE("120,120,255", 0.6), "roofed": LINE("200,80,255", 0.6), "other": LINE("255,255,0", 0.5)})),
    ("stations", "Circuit (derived, pilot)", False, DOT("255,0,255", 1.0)),
    ("track_ribbon", "Circuit (derived, pilot)", True, FILL("0,170,255,90", "0,170,255,0", 0.0)),
    ("track_surface", "Circuit (derived, pilot)", False, FILL("255,140,0,50", "255,140,0", 0.3)),
    ("carriageway", "Circuit (derived, pilot)", False, FILL("none", "255,255,255", 0.5)),
    ("work_area", "Circuit (derived, pilot)", False, FILL("none", "255,255,255,160", 0.3)),
    ("ref_drawing_labels", "Reference: FIA drawing, registered", True, DOT("0,0,255", 1.2)),
    ("ref_drawing_centreline", "Reference: FIA drawing, registered", False, LINE("0,160,0", 0.4, "dash")),
    ("ref_drawing_track", "Reference: FIA drawing, registered", False, FILL("none", "0,220,0", 0.5)),
    ("src_osm_route_ways", "Source: OpenStreetMap", False, LINE("255,60,60", 0.5, "dash")),
    ("src_osm_motorsport", "Source: OpenStreetMap", False, None),
    ("src_osm_buildings", "Source: OpenStreetMap", False, FILL("60,120,255,40", "60,120,255", 0.4)),
    ("src_osm_barriers", "Source: OpenStreetMap", False, LINE("255,200,0", 0.4)),
    ("src_osm_roads", "Source: OpenStreetMap", False, LINE("200,200,200", 0.3)),
    ("src_osm_water", "Source: OpenStreetMap", False, LINE("0,120,255", 0.4)),
    ("src_", "Source: survey map", False, None),          # any other source layer: styled by its shape below
]
RASTERS = [("lidar_low", "Point cloud: standing 0.25-2.5 m", False), ("lidar_intensity", "Point cloud: ground brightness (paint)", False),
           ("lidar_over", "Point cloud: overhead (roofs, trees)", False), ("lidar_ground", "Point cloud: ground height", False),
           ("lidar_density", "Point cloud: ground points per cell", False), ("height_above_ground", "IGN surface minus ground, 0.5 m", False)]

app = QgsApplication([], False); app.initQgis()
proj = QgsProject.instance(); proj.setCrs(QgsCoordinateReferenceSystem(C["crs"])); proj.setTitle(f"{C['name']} {C['layout_year']} (pilot)")
root = proj.layerTreeRoot()
groups = {}
def group(name):
    if name not in groups: groups[name] = root.addGroup(name)
    return groups[name]

names = [r[0] for r in sqlite3.connect(GPKG).execute("select table_name from gpkg_contents where data_type='features' order by table_name")]
done = set()
def add(name, grp, shown, sym):
    lyr = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr")
    if not lyr.isValid(): return
    if isinstance(sym, tuple):
        field, cats = sym
        idx = lyr.fields().indexOf(field)
        values = sorted(str(v) for v in lyr.uniqueValues(idx)) if idx >= 0 else []
        rc = []
        for v in values:
            s = next((s for k, s in cats.items() if v.startswith(k)), None)
            if s: rc.append(QgsRendererCategory(v, s.clone(), v))
        if rc: lyr.setRenderer(QgsCategorizedSymbolRenderer(field, rc))
    elif sym is not None:
        lyr.setRenderer(QgsSingleSymbolRenderer(sym.clone()))
    else:
        g = QgsWkbTypes.geometryType(lyr.wkbType())
        under = "sous" in name or "tunnel" in name
        s = {0: DOT("255,255,0"), 1: LINE("0,255,255" if under else "255,230,0", 0.25), 2: FILL("none", "255,0,200" if under else "255,150,60", 0.4)}.get(int(g) if not hasattr(g, "value") else g.value)
        if s: lyr.setRenderer(QgsSingleSymbolRenderer(s))
        if "topographie" in name and lyr.fields().indexOf("class") >= 0:
            cats = [QgsRendererCategory(v, LINE("0,255,255" if "sous" in str(v) else "255,230,0", 0.3 if "sous" in str(v) else 0.2), str(v)) for v in sorted(map(str, lyr.uniqueValues(lyr.fields().indexOf("class"))))]
            lyr.setRenderer(QgsCategorizedSymbolRenderer("class", cats))
    if name == "ref_drawing_labels":
        lyr.setSubsetString("kind = 'corner'")       # corner numbers only, to find one's way
        st = QgsPalLayerSettings(); st.fieldName = "'T' || \"text\""; st.isExpression = True
        tf = QgsTextFormat(); tf.setFont(QFont("Arial", 14)); tf.setSize(14); tf.setColor(QColor(255, 255, 255))
        buf = QgsTextBufferSettings(); buf.setEnabled(True); buf.setSize(1.2); buf.setColor(QColor(0, 0, 0)); tf.setBuffer(buf); st.setFormat(tf)
        lyr.setLabeling(QgsVectorLayerSimpleLabeling(st)); lyr.setLabelsEnabled(True)
    proj.addMapLayer(lyr, False)
    node = group(grp).addLayer(lyr)
    quiet = ("filaire", "terre_et_mer", "france", "_monaco") if shown is None else ()
    node.setItemVisibilityChecked(bool(shown) if shown is not None else not any(name.endswith(q) or q in name.split("mc_topo_")[-1][:len(q)] for q in quiet))
    done.add(name)

for key, grp, shown, sym in STYLE:
    for n in names:
        if n in done: continue
        if n == key or (key.endswith("_") and n.startswith(key)) or (key == "src_osm_motorsport" and n.startswith(key)):
            add(n, grp, shown, sym)

for stem, title, shown in RASTERS:
    p = D / "derived" / f"{stem}.tif"
    if not p.exists(): continue
    r = QgsRasterLayer(str(p), title)
    if not r.isValid(): continue
    try:
        from qgis.core import QgsSingleBandGrayRenderer, QgsContrastEnhancement, QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer
        if stem == "lidar_intensity":
            ren = QgsSingleBandGrayRenderer(r.dataProvider(), 1); ce = QgsContrastEnhancement(r.dataProvider().dataType(1))
            ce.setContrastEnhancementAlgorithm(QgsContrastEnhancement.ContrastEnhancementAlgorithm.StretchToMinimumMaximum); ce.setMinimumValue(200); ce.setMaximumValue(1500)
            ren.setContrastEnhancement(ce); r.setRenderer(ren)
        elif stem in ("lidar_low", "height_above_ground", "lidar_over"):
            top = 2.5 if stem == "lidar_low" else 12
            sh = QgsColorRampShader(0.25, top); sh.setColorRampType(QgsColorRampShader.Type.Interpolated)
            sh.setColorRampItemList([QgsColorRampShader.ColorRampItem(0.25, QColor(255, 255, 0), "low"), QgsColorRampShader.ColorRampItem(top / 2, QColor(255, 140, 0), ""), QgsColorRampShader.ColorRampItem(top, QColor(220, 0, 0), "high")])
            rs = QgsRasterShader(); rs.setRasterShaderFunction(sh)
            r.setRenderer(QgsSingleBandPseudoColorRenderer(r.dataProvider(), 1, rs))
    except Exception as ex:
        print("raster style skipped:", stem, ex)
    proj.addMapLayer(r, False); group("Rasters: from the point cloud").addLayer(r).setItemVisibilityChecked(shown)

for p in sorted((D / "derived").glob("*")):
    if p.suffix in (".tif", ".vrt") and p.stem not in [s for s, _, _ in RASTERS] and p.stem not in ("ground", "surface"):
        r = QgsRasterLayer(str(p), f"Photograph: {p.stem}")
        if r.isValid():
            proj.addMapLayer(r, False); group("Rasters: photographs").addLayer(r).setItemVisibilityChecked("ortho_20" in p.stem and p.suffix == ".tif")

wa = QgsVectorLayer(f"{GPKG}|layername=work_area", "w", "ogr")
if wa.isValid():
    e = wa.extent(); e.grow(40)
    proj.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(e, proj.crs()))
out = D / f"{C['id']}_{C['layout_year']}.qgz"
proj.write(str(out))
print("wrote", out, "with", len(proj.mapLayers()), "layers")
app.exitQgis()
