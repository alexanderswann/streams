"""Where the card's words on wading start (todaylive.PAR wade): the flows at which depth x speed in the deepest, fastest part
of a usual creek of that size reaches 3.2 and 6.5 sq ft a second.
    python wading.py get <project> <hand_sites.csv> <channel.csv.gz>     USGS's channel measurements at a map's places (one request at a time)
    python wading.py test <hand_sites.csv> <channel.csv.gz>              the line, each place hidden, against the visits and how the crews measured
Depth x speed is flow over width. A V-shaped bed carries 8/3 of the section's mean at its deepest (speed goes as depth^(2/3)); a rounded one 1.75."""
import os, sys, time
import numpy as np, pandas as pd

WD = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/channel-measurements/items"
PEAK, LINE, KID, US = 8 / 3, 3.2, 6.5, 10.0         # sq ft a second: generally safe up to; unsafe for children and the elderly; US crews stay out


def get(project, sites, out):
    os.environ.setdefault("AREA", "lexington_va")
    sys.path.insert(0, f"{project}/scripts")
    import netfetch

    def page(url, **p):
        r = netfetch.get(url, headers=netfetch.usgs_key(url), params=p or None)
        r.raise_for_status()
        time.sleep(1.5)
        return r.json()
    ids, rows = ["USGS-" + x for x in pd.read_csv(sites, dtype={"site_no": str}).site_no], []
    for i in range(0, len(ids), 40):
        j = page(WD, f="json", monitoring_location_id=",".join(ids[i:i + 40]), limit=10000, skipGeometry="true")
        while True:
            rows += [f["properties"] for f in j["features"]]
            n = next((x["href"] for x in j.get("links", []) if x.get("rel") == "next"), None)
            if not n or not j["features"]:
                break
            j = page(n)
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"{len(rows):,} measurements")


def fit(x):
    s = np.sqrt(1 / x.groupby("site").Q.transform("size").to_numpy(float))
    return np.linalg.lstsq(np.column_stack([np.ones(len(x)), np.log(x.Q), np.log(x.A)]) * s[:, None], np.log(x.top.to_numpy()) * s, rcond=None)[0]


def start(b, sq_mi, line=LINE):
    return np.exp((np.log(line) - b[0] - b[2] * np.log(sq_mi)) / b[1])


def test(sites, table):
    d = pd.read_csv(table, low_memory=False)
    for k, c in (("Q", "channel_flow"), ("w", "channel_width"), ("a", "channel_area"), ("v", "channel_velocity")):
        d[k] = pd.to_numeric(d[c], errors="coerce")
    d["site"] = d.monitoring_location_id.str.removeprefix("USGS-")
    d["A"] = d.site.map(pd.read_csv(sites, dtype={"site_no": str}).set_index("site_no").area_km2) / 2.58999
    d = d[(d.Q > 0) & (d.w > 0) & (d.a > 0) & (d.v > 0) & (d.A > 0)]
    d = d[np.abs(np.log(d.a * d.v / d.Q)) < 0.15].copy()
    d["top"] = d.Q / d.w * PEAK
    by = d.measurement_type.fillna("")
    d["waded"] = np.where(by.eq("Wading"), 1.0, np.where(by.str.contains("Bridge|Boat|Cableway"), 0.0, np.nan))
    use = d.Q.between(3, 2000)
    b = fit(d[use])
    print(f"{len(d):,} measurements at {d.site.nunique()} places; the lines: {start(b, 1):.1f} and {start(b, 1, KID):.1f} x (sq mi)^{-b[2] / b[1]:.2f} cfs")
    g = pd.factorize(d.site)[0]
    part, line = np.random.default_rng(0).permutation(g.max() + 1)[g] % 10, np.zeros((2, len(d)))
    for i in range(10):
        b = fit(d[(part != i) & use])
        line[:, part == i] = [start(b, d.A.to_numpy()[part == i], v) for v in (LINE, KID)]
    high = d.Q > 1.5 * d.groupby("site").Q.transform("median")
    for name, x in (("under both", d[high & (d.Q < line[0])]), ("between", d[high & (d.Q >= line[0]) & (d.Q < line[1])]), ("over both", d[high & (d.Q >= line[1])])):
        w = x.waded.dropna()
        print(f"high water, {name}: {len(x):,} visits; over {LINE}: {(x.top > LINE).mean():.1%}, over {KID}: {(x.top > KID).sum():,}, "
              f"over {US:g}: {(x.top > US).sum():,}; crews waded {w.mean():.1%} of {len(w):,}")

    # not high for the date, yet more than usual: does the day's water take the creek over the first line (map_today.js wadeMore())
    # (over the map's own lines, as the page reads them; 2.4 x the usual: from there the page calls it high)
    usual = d.groupby("site").Q.transform("median")
    c, more = 10.5 * d.A ** .37, (d.Q > 1.05 * usual) & (d.Q < 2.4 * usual)
    for name, x in (("over the first line, its usual under it", d[more & (d.Q >= c) & (usual < c)]), ("still under it", d[more & (d.Q < c)])):
        print(f"more than usual, {name}: {len(x):,} visits; over {LINE}: {(x.top > LINE).mean():.1%}, over {KID}: {(x.top > KID).mean():.1%}, over {US:g}: {(x.top > US).mean():.1%}")


if __name__ == "__main__":
    dict(get=get, test=test)[sys.argv[1]](*sys.argv[2:])
