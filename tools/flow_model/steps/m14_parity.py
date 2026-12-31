"""worked examples for the page: 60 stretches a map on two days with real gauge values of 2024, and on a January day with two gauges open and with one -> parity_<map>.json {day, live, rows:[sid, cfs, low, high, how, share, share_low, share_high, wade]}: the page's own sum must give the same. argv: out folder, folder of the tables, maps"""
import sys, json, datetime as dt
sys.path[:0] = ["prod"]
import flowest, numpy as np
dz = np.load("out/days.npz"); q = dz["q"]; si = {s: i for i, s in enumerate(dz["site"])}; d0 = dt.date(2010, 10, 1)
for m in sys.argv[3:]:
    f = flowest.Flow(sys.argv[2], m); r = np.random.default_rng(1); v = f.t.v.values > 0
    pick = np.r_[r.choice(np.flatnonzero(v), 20, replace=False), r.choice(len(f.t), 38, replace=False)]
    sid = list(dict.fromkeys(list(f.own)[:2] + list(f.t.index[pick]))); o = []
    for d, most in ((dt.date(2024, 5, 3), 999), (dt.date(2024, 8, 20), 999), (dt.date(2024, 1, 20), 2), (dt.date(2024, 1, 20), 1)):
        i = (d - d0).days
        live = {s: round(float(np.exp(q[i, si[s]])), 2) for s in f.site if s in si and np.isfinite(q[i, si[s]])}
        if most < 999:                      # the open ones nearest the middle of the map
            c = f.t[["y", "o"]].median(); ab = {s: (f.g[k, 0] - c.y) ** 2 + (f.g[k, 1] - c.o) ** 2 for k, s in enumerate(f.site)}
            live = {s: live[s] for s in sorted(live, key=ab.get)[:most]}
        o.append(dict(day=str(d), live=live, rows=[[s] + [None if a[k] is None else round(a[k], 4) for k in ("cfs", "low", "high")] + [a["how"]] + [None if a[k] is None else round(a[k], 4) for k in ("share", "share_low", "share_high", "wade")] for s in sid for a in [f.at(s, d, live)]]))
    json.dump(o, open(f"{sys.argv[1]}/parity_{m}.json", "w"), separators=(",", ":")); print(m, len(sid), "stretches,", [len(x["live"]) for x in o], "live gauges; with a share", [sum(w[5] is not None for w in x["rows"]) for x in o])
