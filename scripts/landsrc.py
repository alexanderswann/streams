"""Extra land holdings: scripts/land_sources.csv lists state and regional agencies' own boundary layers that PAD-US 4.1
lacks or has out of date. 11c_land.py reads each one that applies to a map (its state is one the map's counties lie in:
derived at build time, never a list of maps) and adds its polygons as PAD-US-shaped holdings, so one rule cuts, ranks
and words them all. A PAD-US holding of the same kind wins an overlap (11c_land.py's rank), so a layer that repeats
PAD-US changes nothing; it adds only where PAD-US has no holding.

A row names the layer (url, where) and, for each PAD-US column, a template: a literal (SFW) or {FIELD}s of the layer
("{sitename}"). value_map turns a field's own words into PAD-US codes: "column:word=code,word=code|column:..." (a layer
value matches a word it starts with, case ignored; a value no word matches stays empty).
  featclass    Fee, Easement or Proclamation (a tribe's land)   own_type, mang_type    FED STAT LOC DIST JNT NGO TRIB PVT UNK
  own_name, mang_name  agency codes (SFW, SDC, ...) as PAD-US 4          loc_own, loc_mang   the body's own name
  des_tp       PAD-US designation code     unit                   the holding's name
  pub_access   OA open, RA open with rules, XA closed, UK unknown          esmt_holder, esmt_type  an easement's holder
"""
import csv, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PAD = {"featclass": "FeatClass", "own_type": "Own_Type", "own_name": "Own_Name", "loc_own": "Loc_Own",
       "mang_type": "Mang_Type", "mang_name": "Mang_Name", "loc_mang": "Loc_Mang", "des_tp": "Des_Tp",
       "unit": "Unit_Nm", "pub_access": "Pub_Access", "esmt_holder": "EsmtHldr", "esmt_type": "EHoldTyp"}


def sources():
    p = os.path.join(HERE, "land_sources.csv")
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(ln for ln in f if not ln.startswith("#")) if r.get("key")]


def applicable(srcs, states):
    """the rows whose state is one of the map's ("US": every map's)"""
    return [s for s in srcs if s["state"] == "US" or s["state"] in states]


def fields_of(src):
    return sorted({m for k in PAD for m in re.findall(r"\{([^}]+)\}", src.get(k) or "")})


def _maps(src):
    out = {}
    for part in (src.get("value_map") or "").split("|"):
        if ":" in part:
            col, pairs = part.split(":", 1)
            out[col.strip()] = [tuple(x.split("=", 1)) for x in pairs.split(",") if "=" in x]
    return out


def holdings(src, props):
    """PAD-US column values for each feature's properties (None where a template gives nothing)"""
    vm, rows = _maps(src), []
    for pr in props:
        row = {}
        for k, col in PAD.items():
            t = src.get(k) or ""
            v = re.sub(r"\{([^}]+)\}", lambda m: "" if pr.get(m.group(1)) is None else str(pr.get(m.group(1))).strip(), t).strip()
            if k in vm:
                low = v.lower()
                v = next((c for w, c in vm[k] if low.startswith(w.strip().lower())), "")
            row[col] = v or None
        rows.append(row)
    return rows
