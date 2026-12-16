"""Lake depth surveys that states publish as an ArcGIS layer (depth contour lines, depth-band polygons or sonar
soundings), read by lake_bathymetry.py with one adapter each. A new layer is a line in LAYERS (state, URL, the field that
holds the depth, its unit, the field that names the lake): the adapter works as ct_contours does, each contour line
belonging to the lake it lies in, no name matching. Every layer here was read on 2026-12-10 (fields, count, depth range);
the unit is the one the publisher's data shows (the deepest value against the lake it belongs to), not an assumption.

  key               state  what                                                       unit   count
  ma_contours       MA     MassWildlife inland bathymetry contours                    ft     27,989 lines
  nj_contours       NJ     NJDEP lake bathymetry contours (0.25 m steps, 2021)        m      1,492 lines
  ga_pfa_contours   GA     DNR Public Fishing Area pond contours                      ft     201 lines
  tn_contours       TN     TWRA lake bathymetry contours (name holds the depth, "10ft")  ft  541 lines
  wv_contours       WV     WV DNR public fishing lake contours                        ft     53,244 lines
  wa_ecy_contours   WA     Ecology lake bathymetry (USGS WSB 43 maps, Chelan, Sammamish, Crescent)  ft  2,776 lines
  pa_coga_bands     PA     COGA depth-band polygons (Centre County)                  ft     9 polygons
  wy_sonar_points   WY     April 2021 sonar soundings (median depth)                  ft     6,639 points
The deepest contour is a lower bound on a lake's depth (the bottom is a little deeper), as for CT's; a sounding layer gives
the deepest sounding.
"""
import re

FT = 0.3048

LAYERS = {
    "ma_contours": dict(
        state="MA", what="MassWildlife lake depth contours", unit="ft", name="NAME", depth="DEPTH", kind="lines",
        url="https://arcgisserver.digital.mass.gov/arcgisserver/rest/services/AGOL/MassWildlife_Inland_Bathymetry/FeatureServer/0",
        src="MassWildlife bathymetric survey"),
    "nj_contours": dict(
        state="NJ", what="NJDEP lake bathymetry contours", unit="m", name="WATBODNM", depth="VAL2NUM", kind="lines",
        url="https://services1.arcgis.com/QWdNfRs7lkPq4g4Q/arcgis/rest/services/Lake_Bathymetry_Contours_in_New_Jersey/FeatureServer/1",
        src="NJDEP bathymetric survey"),
    "ga_pfa_contours": dict(
        state="GA", what="Georgia DNR Public Fishing Area pond contours", unit="ft", name=None, depth="Depth", kind="lines",
        url="https://services6.arcgis.com/9QlSLDqa0P1cHLhu/arcgis/rest/services/PFA_Bathymetry/FeatureServer/0",
        src="Georgia DNR bathymetric survey"),
    "tn_contours": dict(
        state="TN", what="TWRA lake bathymetry contours", unit="ft", name="Waterbody", depth="Name", kind="lines",
        url="https://services3.arcgis.com/PWXNAH2YKmZY7lBq/arcgis/rest/services/Lake_Bathymetry_Contours/FeatureServer/0",
        src="TWRA bathymetric survey"),
    "wv_contours": dict(
        state="WV", what="WV DNR public fishing lake contours", unit="ft", name="LakeName", depth="Contour", kind="lines",
        url="https://services9.arcgis.com/SQbkdxLkuQJuLGtx/arcgis/rest/services/West_Virginia_Public_Fishing_Lake_Contours/FeatureServer/9",
        src="WV DNR bathymetric survey"),
    "wa_ecy_contours": dict(
        state="WA", what="Washington Ecology lake bathymetry", unit="ft", name="GNIS_Name", depth="Depth", kind="lines",
        url="https://services.arcgis.com/6lCKYNJLvwTXqrmp/arcgis/rest/services/ECY/FeatureServer/3",
        src="Washington Ecology bathymetry (USGS lake maps)"),
    "pa_coga_bands": dict(
        state="PA", what="Centre County COGA lake depth bands", unit="ft", name=None, depth="Cont_dep", kind="bands",
        url="https://services.arcgis.com/CPq7UDkBXVRqtgLR/arcgis/rest/services/COGA_depth_contours/FeatureServer/0",
        src="COGA bathymetric survey"),
    "wy_sonar_points": dict(
        state="WY", what="Wyoming April 2021 sonar soundings", unit="ft", name=None, depth="Depth_Median__ft_", kind="points",
        url="https://services6.arcgis.com/TtxLb6QYNGSSARuk/arcgis/rest/services/Apr21_BathyPoints_All/FeatureServer/1",
        src="Wyoming sonar survey (April 2021)"),
}

# coverage as sources.BATHYMETRY states it: the layer's state (a layer not meant to cover the whole state gives boxes)
COVERAGE = {k: dict(what=v["what"], states=(v["state"],)) for k, v in LAYERS.items()}


def _depth(v, kind, unit):
    """The layer's depth value as feet (a contour's name like '10ft' or '0.25 m' holds it as text)."""
    if isinstance(v, str):
        m = re.search(r"-?\d+(?:\.\d+)?", v)
        if not m:
            return None
        v = float(m.group())
    try:
        v = abs(float(v))
    except (TypeError, ValueError):
        return None
    return v / FT if unit == "m" else v


def adapter(key):
    """The lake_bathymetry.py adapter for LAYERS[key]: (lk, bounds_ll) -> (contour rows, {lid: depth facts})."""
    c = LAYERS[key]

    def read(lk, bounds_ll):
        import numpy as np, pandas as pd, geopandas as gpd, shapely
        from config import CRS
        from geomatch import esri
        fields = ",".join(f for f in (c["depth"], c.get("name")) if f)
        g = esri(c["url"], bounds_ll, fields)
        if not len(g):
            return [], {}
        g = gpd.GeoDataFrame(g, crs=4326).to_crs(CRS)
        g["ft"] = [_depth(v, c["kind"], c["unit"]) for v in g[c["depth"]]]
        g = g[g.ft.notna() & (g.ft > 0)]
        if c["kind"] == "bands":
            g["geometry"] = g.geometry.boundary
        near = lk[["lid", "geometry"]].assign(geometry=lk.buffer(30))
        j = gpd.sjoin(g, near, predicate="within" if c["kind"] != "bands" else "intersects", how="inner")
        rows, facts = [], {}
        for lid, d in j.groupby("lid"):
            nm = d[c["name"]].mode().iat[0] if c.get("name") and d[c["name"]].notna().any() else None
            dmax = float(d.ft.max())
            src = f"{c['src']}{' of ' + nm if isinstance(nm, str) else ''}"
            if c["kind"] == "points":
                facts[lid] = dict(max_ft=dmax, mean_ft=float(d.ft.mean()), src=src,
                                  note=f"deepest of {len(d):,} sonar soundings: {dmax:.0f} ft",
                                  survey_name=nm if isinstance(nm, str) else None)
                continue
            step_major = 10 if dmax <= 40 else 20
            rows += [dict(lid=lid, depth_ft=float(f), depth_m=round(float(f) * FT, 1),
                          major=bool(abs(f / step_major - round(f / step_major)) < 1e-6), src=src, geometry=geo)
                     for f, geo in zip(d.ft, d.geometry)]
            facts[lid] = dict(max_ft=dmax, mean_ft=None, src=src,
                              note=f"deepest contour {round(dmax, 1):g} ft: the bottom is a little deeper",
                              survey_name=nm if isinstance(nm, str) else None)
        return rows, facts

    read.__name__ = key
    return read
