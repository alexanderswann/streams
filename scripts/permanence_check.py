"""Measures the stored flow-permanence observations (permanence.py) against NHD's class and the pipeline's flow class.

Validation evidence only: it changes no score, class or map. For an area it reads
  data/raw/<area>/_shared/flow/permanence_<slug>.csv.gz      the observations, each joined to an NHDPlus V2 line (comid)
  data/raw/<area>/_shared/flow/permanence_prob_*.csv.gz       the probability sets (3DHP lines, look-up tables)
  data/raw/<area>/_shared/flow/nhdplus_v2.gpkg                NHD's class per line (FCode 46006 / 46003 / 46007)
  output/<region>/flow_streams.csv  (every region folder that has one; 05b_flow.py's water_class per comid), if built.
Without flow_streams.csv (not built in this clone) only the NHD comparison is made, and it says so: a laptop build runs
05b_flow.py for the area and then this script.

Counts, per source and observed state: the observations on each NHD class and each pipeline class, the ones that
contradict a class (a dry reading on a perennial line or a year-round reach; a flowing reading on an ephemeral line or a
mostly-dry reach), and the ones that would raise a class (flowing on an intermittent line or a seasonal reach). A
reading in July-October (the flow model's dry season) is counted apart. Probability sets: mean probability of a dry day
by NHD class and by pipeline class.
  python3 permanence_check.py <area> [--root clone] [--out file.csv]
"""
import os, sys, glob, argparse
import numpy as np, pandas as pd, geopandas as gpd

NHD = {46006: "perennial", 46003: "intermittent", 46007: "ephemeral"}
EXPECT = {"year-round": "flowing", "usually flows": "flowing", "seasonal": "discontinuous", "mostly dry": "dry"}


def verdict(state, cls):
    """How an observed state sits against a class of NHD (perennial/intermittent/ephemeral) or of the pipeline."""
    perennial = cls in ("perennial", "year-round")
    wet = cls in ("perennial", "year-round", "usually flows")
    dry = cls in ("ephemeral", "mostly dry")
    if state == "dry":
        return "contradicts (dry on a perennial/year-round line)" if perennial else "consistent"
    if state == "flowing":
        return "contradicts (flowing on an ephemeral/mostly-dry line)" if dry else ("would raise" if cls in ("intermittent", "seasonal") else "consistent")
    if state == "discontinuous":
        return "consistent" if cls in ("intermittent", "seasonal") else ("would raise" if dry else "would lower")
    return "no state"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("area")
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    flow = f"{a.root}/data/raw/{a.area}/_shared/flow"
    v2 = gpd.read_file(f"{flow}/nhdplus_v2.gpkg", ignore_geometry=True)[["comid", "fcode", "totdasqkm"]]
    v2["nhd"] = v2.fcode.map(NHD).fillna("other (stream/river, artificial path)")
    fs = [pd.read_csv(f, usecols=lambda c: c in ("comid", "water_class", "below_dam", "below_div")) for f in glob.glob(f"{a.root}/output/*/flow_streams.csv")]
    fs = pd.concat(fs).drop_duplicates("comid") if fs else None
    print(f"[{a.area}] NHD lines {len(v2)}; pipeline flow_streams.csv: " + (f"{len(fs)} reaches" if fs is not None else
          "NOT BUILT in this clone (a laptop build runs 05b_flow.py, then this script)"))
    rows = []
    for f in sorted(glob.glob(f"{flow}/permanence_*.csv.gz")):
        name = os.path.basename(f)[len("permanence_"):-len(".csv.gz")]
        d = pd.read_csv(f, low_memory=False, usecols=lambda c: not c.startswith("raw_") or c == "raw_state")
        if name.startswith("prob_"):
            d = d.merge(v2, on="comid", how="inner") if "comid" in d else d
            pc = "prob_one_dry_day" if "prob_one_dry_day" in d else "prob"
            if pc not in d or not len(d):
                continue
            if fs is not None:
                d = d.merge(fs[["comid", "water_class"]], on="comid", how="left")
            for key in ["nhd"] + (["water_class"] if fs is not None else []):
                for k, g in d.groupby(key, dropna=False):
                    rows.append(dict(set=name, against=key, cls=k, state="(probability)", n=len(g), mean_prob=round(g[pc].mean(), 3),
                                     share_prob_ge_half=round((g[pc] >= 0.5).mean(), 3)))
            continue
        d = d[d.comid.notna()].merge(v2, on="comid", how="left")
        if not len(d):
            rows.append(dict(set=name, against="nhd", cls="(none joined)", state="", n=0))
            continue
        month = pd.to_datetime(d.date, errors="coerce").dt.month
        d["summer"] = month.between(7, 10)
        d["sets"] = name
        if fs is not None:
            d = d.merge(fs[["comid", "water_class"]], on="comid", how="left")
        for key in ["nhd"] + (["water_class"] if fs is not None else []):
            for (k, st, sm), g in d.groupby([d[key].fillna("(no reach)"), "state", "summer"]):
                rows.append(dict(set=name, against=key, cls=k, state=st, summer=bool(sm), n=len(g), verdict=verdict(st, k)))
    r = pd.DataFrame(rows)
    out = a.out or f"{flow}/permanence_check.csv"
    r.to_csv(out, index=False)
    if len(r):
        o = r[r.verdict.notna() & (r.set != "flowper_compiled")] if "verdict" in r else r.iloc[0:0]   # (it repeats the yearly sets)
        if len(o):
            print(o.groupby(["set", "against", "verdict"]).n.sum().to_string())
            print("\nobserved state x NHD class (all sets):")
            print(o[o.against == "nhd"].pivot_table(index="state", columns="cls", values="n", aggfunc="sum", fill_value=0).to_string())
        pr = r[r.state == "(probability)"]
        if len(pr):
            print("\nprobability sets (mean probability of a dry day, share >= 0.5):")
            print(pr.to_string(index=False))
    print("written", out)


if __name__ == "__main__":
    main()
