"""The usual late-summer low flow of every stretch of a map as the flow model has it, for the cards' low-flow step
(scripts/handflow.py, learned()): one figure behind the card and the live flow. The step takes the middle of its own figure and
this one where its own test lets it in (gate_learned(): the measured places of the map, each from a model that never saw its
river, its 25-mile square, itself)."""
import os
import numpy as np, pandas as pd
import describe
import flowlearn as FL
import rocks
import stretches as S
import train

HERE = os.path.dirname(os.path.abspath(__file__))
HIDDEN = f"{HERE}/hidden_lows.npz"                 # place ("map:site"), river, square: ln cfs a km2 with those hidden
_made = {}


def as_card(lon):
    """ln of what lies between the two late-summer lows. The model's is the middle flow of the lowest half-month, July to October: what the day's
    news is counted from. The card's is each summer's lowest monthly mean, the middle summer (handflow.usual_lows()): storms count in it, and
    the driest month is another one each year. At 991 gauges the card's is 1.16 times the model's in the East (eight in ten between 0.88
    and 1.62), the same in the West (Dec 31, 2026; steps/w32_cardlow.py, w37_ratio.py)"""
    return np.where(np.asarray(lon, float) > -100, np.log(1.16), 0.0)


def frame(s):
    """the reaches of the build (metric CRS; sid, geometry, area_full_km2, area_km2, comid, flow_src, FOUR, carb_ws) as
    stretches.table() has them from a finished map"""
    import geopandas as gpd, shapely
    d = pd.DataFrame({c: pd.to_numeric(s[c], errors="coerce").to_numpy(float) if c in s else np.nan for c in S.FOUR + ["carb_ws", "comid", "area_full_km2", "area_km2"]}, index=range(len(s)))
    line = [p if p.geom_type == "LineString" else max(p.geoms, key=lambda q: q.length) for p in s.geometry.to_crs(4326)]
    d["sid"] = s.sid.astype(str).to_numpy(object)
    d["src"] = s.flow_src.astype(str).to_numpy(object) if "flow_src" in s else ""
    d["km2"] = np.maximum(np.where(d.area_full_km2 > 0, d.area_full_km2, d.area_km2), .03)
    mid = shapely.line_interpolate_point(np.asarray(line, object), .5, normalized=True)
    d["lon"], d["lat"] = shapely.get_x(mid), shapely.get_y(mid)
    ends = lambda n: np.array([p.coords[n][:2] for p in line])
    d["down"] = S.network(ends(0), ends(-1), d.km2.to_numpy())
    d["line"] = line
    return d


def cold(d, raw):
    f, g = f"{raw}/water_temp_near.csv", f"{raw}/flow/nhdplus_v2_paths.csv"
    if not (os.path.exists(f) and os.path.exists(g)):
        return np.zeros(len(d))
    p = pd.read_csv(g).drop_duplicates("comid").set_index("comid").levelpathi
    path = p.reindex(d.comid).to_numpy(float).copy()
    path[d.src.eq("scaled").to_numpy()] = np.nan
    return S.cold(p, pd.read_csv(f), path, d.km2.to_numpy())


def of_map(s, area, raw, keep, prism, bedrock, spring_flows, places=f"{HERE}/places.npz"):
    """ln cfs of the usual low per reach, in the card's quantity (as_card()), measured places not laid on it: that is the
    cards' own step's work. None where the map's descriptions aren't there"""
    if not (os.path.isdir(keep) and any(n.startswith(f"{area}_0") for n in os.listdir(keep))):
        return None
    describe.PRISM = prism
    d = frame(s)
    key = (area, tuple(d.sid), round(float(d.km2.sum()), 3))
    if key in _made:
        return _made[key]
    P = FL.Places(places)
    X, four, _ = S.described(d, train.held(keep, area), train.held(keep, f"area_{area}"))
    assert list(X.columns) == list(P.names)
    y, _ = FL.usual(P, X.values, four, d.lat, d.lon, d.km2.to_numpy(), (d.lon.min(), d.lat.min(), d.lon.max(), d.lat.max()), P.closed, FL.limestone(P.names, X.values, d.carb_ws.to_numpy()), cold(d, raw),
                    rocks.shale(d.line.to_numpy(), d.down.to_numpy(), d.km2.to_numpy(), bedrock),
                    rocks.fed_by(d.line.to_numpy(), d.down.to_numpy(), d.km2.to_numpy(), spring_flows))
    y, _ = FL.along(y, d.km2.to_numpy(), d.down.to_numpy(), np.zeros(len(d), bool))
    _made[key] = y[:, FL.SUMMER].min(1) + np.log(d.km2.to_numpy()) + as_card(d.lon)
    return _made[key]


def hidden(keys, ln_km2):
    """(river hidden, 25-mile square hidden): ln cfs, the card's quantity too, at measured places ("map:site"), brought to their drainage; nan where the
    model holds no such place"""
    z = np.load(HIDDEN)
    at = {str(k): i for i, k in enumerate(z["place"])}
    i = np.array([at.get(str(k), -1) for k in keys], int)
    return tuple(np.where(i >= 0, z[n].astype(float)[i], np.nan) + ln_km2 for n in ("river", "square"))


LEAN_MI, LEAN_SIZE, LEAN_ROCK, LEAN_HELD = 80.0, 5.0, 5.0, 1.0      # chosen on the other maps for each map (steps/y5_lean.py)


def lean(at, by, miss, same=None):
    """What the model misses around here by the card's own reading of the measured places, ln, per row of at: the weighted middle of
    miss (ln measured less ln model, the place's river hidden from the model) over the places by, near ones first (80 miles), like
    size and rock a little; one place's weight says nothing is missed. A river counts as one place, about. at, by: x, y (m),
    ln_ka, carb; by: group (its river). same: at x by, the places at must not hear (its own river, in a test).
    Learned on the other maps it took the miss of Virginia's creeks under 25 sq mi from 0.618 to 0.585, over all 14 maps from
    0.503 to 0.481 (rivers hidden, Dec 31, 2026). No learner that saw more of the creek did better"""
    a, b = (np.c_[t.x, t.y].astype(float) / 1609.344 for t in (at, by))
    la, lb, ca, cb = (np.nan_to_num(np.asarray(t, float)) for t in (at.ln_ka, by.ln_ka, at.carb, by.carb))
    m = np.clip(np.asarray(miss, float), -1.5, 1.5)
    out = np.zeros(len(at))
    if len(m) < 10:
        return out
    n = 1 / np.sqrt(by.groupby("group").group.transform("size").to_numpy(float))
    o = np.argsort(m, kind="stable")
    m, z = m[o], np.searchsorted(m[o], 0)
    for i in range(0, len(at), 4000):
        j = slice(i, i + 4000)
        w = np.exp(-np.hypot(a[j, None, 0] - b[None, :, 0], a[j, None, 1] - b[None, :, 1]) / LEAN_MI - abs(la[j, None] - lb) / LEAN_SIZE - abs(ca[j, None] - cb) / LEAN_ROCK) * n
        w = (w if same is None else w * ~same[j])[:, o]
        c = np.cumsum(w, 1)
        under = c[:, z - 1] if z else np.zeros(len(c))
        half = (c[:, -1] + LEAN_HELD) / 2
        c[:, z:] += LEAN_HELD
        v = m[np.minimum((c < half[:, None]).sum(1), len(m) - 1)]
        out[j] = np.where((under < half) & (under + LEAN_HELD >= half), 0.0, v)
    return out
