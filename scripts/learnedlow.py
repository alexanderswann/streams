"""The late-summer low flow of a stretch as learned from every place USGS measured on all maps (tools/learned_low/), read
without scikit-learn: two forests of plain decision trees in learned_low.npz, one that says the flow itself (cfs a km2) and
one that says what to multiply the flow model's figure by; the learned figure is their middle (in ln), and what the trees
left over at the measured places near by of like size. handflow.py takes the middle of it and of the card's own figure, on a
map whose own hidden places gain by it.

  features()  what the trees ask of a stretch: only what the build holds for every map
  predict()   ln cfs per stretch, the same numbers scikit-learn gives (tests/test_learned_low.py)
  hidden()    the same at the places the trees were grown on, each from trees that never saw its river: what a map's gate
              (handflow.gate()) judges them by. A place the trees never saw needs none of that"""
import os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.realpath(__file__))
FILE = f"{HERE}/learned_low.npz"
FLOOR = 0.01                # cfs, as in handflow.py
NONE = -99.0                # what isn't known
NAMES = ["ln_km2", "lat", "lon", "elev", "grad", "carb", "air", "canopy", "order", "times", "nf7", "nf8", "nf9", "nf10", "qa7", "qa8", "qa9", "qa10", "model"]
SPAN = (0.33, 40.0)         # NHDPlus's segment speaks for a stretch whose own drainage it is (0.33 to 3 times) or, for a creek
                            # without a segment of its own, the one it flows into (up to 40 times bigger; `times` says it)


def features(s, flow_dir):
    """n x len(NAMES), float32. s: the reaches (any CRS; area_full_km2, area_km2, elev_m, gradient_pct, carb_ws, air_aug,
    canopy_pct, comid, dry_cfs); flow_dir: 02b's folder."""
    import geopandas as gpd
    n = len(s)
    num = lambda c: pd.to_numeric(s[c], errors="coerce").to_numpy(float) if c in s else np.full(n, np.nan)
    km2 = np.where(np.isfinite(num("area_full_km2")), num("area_full_km2"), num("area_km2"))
    km2 = np.maximum(np.nan_to_num(km2, nan=0.05), 0.05)
    mid = gpd.GeoSeries(s.geometry.interpolate(0.5, normalized=True)).to_crs(4326)
    v = gpd.read_file(f"{flow_dir}/nhdplus_v2.gpkg", ignore_geometry=True).drop_duplicates("comid").set_index("comid")
    nf = pd.DataFrame(index=pd.Index([], dtype=float))         # (a map without the Natural Flows model: not known)
    if os.path.exists(f"{flow_dir}/natural_flows.csv"):
        nf = pd.read_csv(f"{flow_dir}/natural_flows.csv")
        nf = nf[(nf.variable == "estimated") & (nf.statistic == "mean")].groupby(["comid", "month"]).value.median().unstack()
    c = pd.to_numeric(s.comid, errors="coerce") if "comid" in s else pd.Series(np.nan, index=s.index)
    at = lambda t, k: pd.to_numeric(t[k], errors="coerce").reindex(c).to_numpy(float) if k in t else np.full(n, np.nan)
    da = at(v, "totdasqkm")
    with np.errstate(all="ignore"):
        times = da / km2
        ok = (times > SPAN[0]) & (times < SPAN[1])
        per = lambda q: np.where(ok, np.log(np.maximum(q / np.maximum(da, 0.01), 1e-4)), np.nan)
        x = {"ln_km2": np.log(km2), "lat": mid.y.to_numpy(), "lon": mid.x.to_numpy(), "elev": num("elev_m"),
             "grad": np.log(np.maximum(num("gradient_pct"), 0.05)), "carb": num("carb_ws"), "air": num("air_aug"), "canopy": num("canopy_pct"),
             "order": np.where((times > 0.5) & (times < 2), at(v, "streamorde"), np.nan), "times": np.log(np.clip(times, 0.1, 100)),
             **{f"nf{m}": per(at(nf, m)) for m in (7, 8, 9, 10)}, **{f"qa{m}": per(at(v, f"qa_{m:02d}")) for m in (7, 8, 9, 10)},
             "model": np.log(np.maximum(num("dry_cfs"), FLOOR)) - np.log(km2)}
    x = np.column_stack([x[k] for k in NAMES]).astype("f4")
    return np.where(np.isfinite(x), x, np.float32(NONE))


def near(x, t, step=4000):
    """What the trees left over at the measured places, for the rows of x: by distance and by drainage (t["over"]: sill,
    miles, ln of the drainages' ratio, and a wider part's sill and miles; t["over_w"]: the places' weights)."""
    a, mi, size, b, wide = t["over"].astype(float)
    at = lambda lat, lon: np.column_stack([lon * np.cos(np.radians(lat)), lat]) * 69.0
    p, q = t["over_place"].astype(float), x[:, [NAMES.index(k) for k in ("lat", "lon", "ln_km2")]].astype(float)
    pp, qq, out = at(p[:, 0], p[:, 1]), at(q[:, 0], q[:, 1]), np.zeros(len(x))
    for i in range(0, len(x), step):
        d = np.hypot(qq[i:i + step, None, 0] - pp[None, :, 0], qq[i:i + step, None, 1] - pp[None, :, 1])
        out[i:i + step] = (a * np.exp(-d / mi - np.abs(q[i:i + step, None, 2] - p[None, :, 2]) / size) + b * np.exp(-d / wide)) @ t["over_w"].astype(float)
    return out


def _forest(x, t, which):
    """The mean of a forest's trees for the rows of x. t[which + "_..."]: the nodes of all trees one after the other, a tree's
    left child being the next node; feat < 0: a leaf, whose value stands in cut."""
    feat, cut, right, first = (t[f"{which}_{k}"] for k in ("feat", "cut", "right", "first"))
    out, rows = np.zeros(len(x)), np.arange(len(x))
    for f in first:
        at = np.full(len(x), f)
        go = rows
        while len(go):
            k = at[go]
            go, k = go[feat[k] >= 0], k[feat[k] >= 0]
            if len(go):
                at[go] = np.where(x[go, feat[k]] <= cut[k], k + 1, f + right[k])
        out += cut[at]
    return out / len(first)


def predict(x, t=None):
    """ln cfs per row of features(): the middle of the two forests, and near()."""
    t = t or load()
    model, km2 = x[:, NAMES.index("model")].astype(float), x[:, NAMES.index("ln_km2")].astype(float)
    return 0.5 * (_forest(x, t, "flow") + np.maximum(model, -20.0) + _forest(x, t, "times")) + km2 + near(x, t)


def load(path=FILE):
    """The trees; None without the file."""
    if not os.path.exists(path):
        return None
    with np.load(path, allow_pickle=False) as z:
        t = {k: z[k] for k in z.files}
    assert list(t["names"]) == NAMES, "learned_low.npz was made for other features: run tools/learned_low/train.py again"
    return t


def hidden(sites, ln_cfs, t, by="hidden"):
    """ln_cfs (predict() at the places, "map:site"), with the figure of trees that never saw its river (by "square": its
    25-mile square) where a place was learned from, on this map or on another one that reaches there."""
    own = dict(zip(t["place"].astype(str), t[f"place_{by}"].astype(float)))
    any_map = {k.split(":", 1)[1]: v for k, v in own.items()}
    return np.array([own.get(str(k), any_map.get(str(k).split(":", 1)[1], v)) for k, v in zip(sites, ln_cfs)], float)
