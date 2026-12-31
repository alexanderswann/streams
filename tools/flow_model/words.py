"""The last step before a page takes a new table: the warnings about big water that the page to be replaced shows stay where no
measurement speaks against them (silence must not read as safe). Made anew for every table, never copied from the one before.
The rule is the page's own (tools/today_test/flow_model/savewords.py and keepwords.py); this gives it what it reads:
the exact yearly curves (the packed ones cut a peak) and the map's gauges on the stretches of THIS build.

words.py <map> --page <folder of the page to be replaced> --old <output folder of the build it was made from> --built <the new
build's output folder> --out <folder with the new table> --keep <train.py's keep> --gauges <F.csv> --theirs <folder of the two
scripts> --scripts <the page's scripts folder> --work <a folder for the pieces>"""
import argparse, io, json, gzip, base64, os, shutil, subprocess, sys
import numpy as np
import pandas as pd
import stretches as S


def stand(folder, area, built, words):
    """keepwords.py lets a gauge with three years on the stretch take a warning back, whatever the river's other gauge says
    (Dog River, late March: 113 cfs by the old gauge on it, 134 by the one below, the line at 130). In doubt it stays"""
    d = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{folder}/{area}_flow.csv.gz.b64").read()))), dtype={"g": str})
    for k in ("q", "m"):
        d[k] = d[k].astype("Int64")
    text = open(f"{built}/today_data.js").read()
    D = json.JSONDecoder().raw_decode(text, text.index("{"))[0]
    med = {g[0]: 10 ** (g[5] + np.array(g[6]).reshape(24, -1)[:, D["pc"].index(50)] / 100) for g in D["g"]}
    km2 = pd.read_csv(f"{built}/stream_reaches_ranked.csv", usecols=["sid", "area_full_km2"], low_memory=False).drop_duplicates("sid").set_index("sid").area_full_km2.reindex(d.sid).values
    line = 30 * np.maximum(km2 * .386102, .01) ** .37
    shapes, on = np.array(json.load(open(f"{folder}/{area}_flow.json"))["shapes"], float), np.arange(24)
    back = 0
    for i in np.flatnonzero(d.sid.isin(list(words)).values & d.g.isin(list(med)).values & ((d.x == 0) | (d.w == "c")).values):
        if pd.isna(d.q[i]) or not 67 <= d.q[i] <= 150:
            continue
        had = words[d.sid[i]][0] >> on & 1 > 0
        now = (np.exp((d.l[i] + shapes[d.s[i]]) / 100) >= line[i]) | (int(d.keep[i]) >> on & 1 > 0)
        more = had & ~now & (med[d.g[i]] * float(d.q[i]) / 100 >= line[i])
        if more.any():
            d.loc[i, "keep"] = int(d.keep[i]) | int((1 << on)[more].sum())
            d.loc[i, "keepq"] = int(d.keepq[i]) & ~int((1 << on)[more].sum())
            back += int(more.sum())
    print(f"{area}: {back} half-months stay all the same: the river's gauge is over the line")
    return d


def main():
    a = argparse.ArgumentParser()
    a.add_argument("area")
    for k in ("page", "old", "built", "out", "keep", "gauges", "theirs", "scripts", "work"):
        a.add_argument("--" + k, required=True)
    o = a.parse_args()
    m, W = o.area, os.path.abspath(f"{o.work}/{o.area}")
    os.makedirs(f"{W}/page", exist_ok=True)
    names = [f"{m}_flow.csv.gz.b64", f"{m}_flow.json"]
    for f in names:
        shutil.copy(f"{o.out}/{f}", f"{W}/page/{f}")
    t = pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{o.out}/{names[0]}").read())))).sid.astype(str).values
    z = np.load(f"{o.keep}/filled_{m}.npz")
    if not np.array_equal(z["sid"], t):
        raise SystemExit("the exact curves are not this table's: run train.py again")
    pd.DataFrame(z["Q"], columns=[f"h{h}" for h in range(24)]).assign(sid=z["sid"]).to_csv(f"{W}/flow_{m}.csv", index=False)
    s = S.table(o.built)
    F = pd.read_csv(o.gauges, dtype={"site_no": str}, low_memory=False)
    F = F[F["map"] == m].reset_index(drop=True)
    now = S.standing(s, s.line.values, F.lat.values, F.lon.values, F.km2.values, F.sid.astype(str).values)
    print(f"{len(F)} gauges, {int((now == '').sum())} on no stretch, {int((now != F.sid.astype(str).values).sum())} numbered otherwise in this build")
    F.assign(sid=now)[now != ""].to_csv(f"{W}/F.csv", index=False)
    run = lambda *v: subprocess.run([sys.executable, "-W", "ignore", *v], cwd=W, check=True, env=dict(os.environ, SCRIPTS=os.path.abspath(o.scripts), AREA=m))
    p = os.path.abspath
    run(p(f"{o.theirs}/savewords.py"), p(o.page), p(o.old), f"{W}/words.json")
    run(p(f"{o.theirs}/keepwords.py"), m, f"{W}/words.json", p(o.old), p(o.built), f"{W}/page")
    d = stand(f"{W}/page", m, o.built, json.load(open(f"{W}/words.json")))
    b = base64.b64encode(gzip.compress(d.to_csv(index=False).encode(), 9, mtime=1)).decode()
    open(f"{o.out}/{names[0]}", "w").write("\n".join(b[i:i + 100] for i in range(0, len(b), 100)) + "\n")


if __name__ == "__main__":
    main()
