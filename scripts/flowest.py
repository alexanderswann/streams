"""How much water a creek stretch carries on a day: cfs, with a low and a high end, "measured" or "estimated".

    f = Flow("data/today", "lexington_va")
    f.at("maury:s120", "2026-08-14", {"02021500": 95.0, ...})
    -> {"cfs": 3.1, "low": 1.9, "high": 5.2, "how": "estimated", "why": "...", "figure": True,
        "usual": 4.0, "share": 0.78, "share_low": 0.55, "share_high": 1.12, "rise": None}
share: today's flow over the creek's own usual for the date, much surer than the cfs (its usual need not be known); None where
nobody can tell: below a dam, or no live gauge within 60 miles. rise: what the share was multiplied by since yesterday (`before`).
wade: the cfs to hold against the line from which wading is dangerous, never under `high`: for the warning, not for the card's figure.

The usual flow of the stretch for the date (learned from the country's gauges: tools/flow_model) x the news of the live
gauges around: how far each stands from its own usual, blended by distance, by drainage and by how alike the two basins are
in warmth and rain. The page's map_today.js does the same sum; tests/test_flow_est.py holds both to one answer.

A stretch with a live gauge of its own is measured. None below a dam that holds back the river, below a diversion, on a side
arm or a lake: there the water is a man's choice or a share nobody measured, and it says so. An estimate never says a creek
is dry: its low end may lie near nothing, the words stay "estimated". figure: whether a map may print the middle number
(cfs_ok of its hidden gauges, and a creek of the size they stand for); else the range alone.

No package beyond numpy and pandas."""
import base64, datetime as dt, gzip, io, json, os
import numpy as np, pandas as pd

WHY = dict(d="below a dam that holds back the river", c="on clay, where the usual flow isn't known", v="below a diversion", s="a side arm of a bigger river", l="a lake")


def place(day):
    """the date on the scale of the 24 half-months: whole at the middle of each (map_today.js place())"""
    d = day if isinstance(day, dt.date) else dt.date.fromisoformat(str(day)[:10])
    return 2 * (d.month - 1) + (d.day - 8) / 15


def between(v, x):
    a, f = int(np.floor(x)), x - np.floor(x)
    return v[a % 24] * (1 - f) + v[(a + 1) % 24] * f


def miles(lat, lon, lat2, lon2):
    a, b, c, d = map(np.radians, (lat, lon, lat2, lon2))
    h = np.sin((c - a) / 2) ** 2 + np.cos(a) * np.cos(c) * np.sin((d - b) / 2) ** 2
    return 3958.8 * 2 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


class Flow:
    def __init__(self, folder, area):
        raw = gzip.decompress(base64.b64decode(open(os.path.join(folder, f"{area}_flow.csv.gz.b64")).read()))
        self.t = pd.read_csv(io.BytesIO(raw), dtype={"g": str}).drop_duplicates("sid").set_index("sid")
        self.j = json.load(open(os.path.join(folder, f"{area}_flow.json")))
        g = self.j["gauges"]                     # {site: [lat, lon, ln km2, warmth, ln rain, the stretch it stands on, 24 x 100 ln cfs, its river]}
        self.site = list(g)
        self.g = np.array([[*g[s][:5], g[s][7] if len(g[s]) > 7 else 0] for s in self.site], float)
        self.usual_g = np.array([g[s][6] for s in self.site], float) / 100
        self.own = {g[s][5]: k for k, s in enumerate(self.site) if g[s][5]}
        self._held = {}

    def like(self, a, b):
        """how alike two sets of places are, by miles, drainage, warmth and rain (0 to 1), and by the river they share"""
        p = self.j["like"]
        off = miles(a[:, None, 0], a[:, None, 1], b[None, :, 0], b[None, :, 1]) / p["miles"]
        for k, name in ((2, "size"), (3, "warmth"), (4, "rain")):
            off = off + np.abs(a[:, None, k] - b[None, :, k]) / p[name]
        one = (a[:, None, 5] == b[None, :, 5]) & (a[:, None, 5] > 0)
        return np.exp(-off) + one * p.get("river", 0) * np.exp(-np.abs(a[:, None, 2] - b[None, :, 2]) / p.get("river_size", 1))

    def news(self, day, live):
        """the live gauges' standing against their own usual (ln), and the weights that carry it anywhere"""
        key = (str(day)[:10], tuple(sorted(live.items())))
        if key not in self._held:
            p, x = self.j["like"], place(day)
            k = [i for i, s in enumerate(self.site) if live.get(s) is not None and np.isfinite(live[s]) and live[s] >= 0]
            r = np.array([np.log(max(live[self.site[i]], .01)) - between(self.usual_g[i], x) for i in k])
            w = np.linalg.solve(self.like(self.g[k], self.g[k]) + p["mean"] + p["noise"] * np.eye(len(k)), r) if len(k) else None
            self._held = {key: (np.array(k, int), r, w)}
        return self._held[key]

    def at(self, sid, day, live=None, hide=(), before=None):
        """before: yesterday's live gauges, for `rise`; hide: gauges to leave out (tests)"""
        v = self._at(sid, day, live, hide)
        if before is not None and v["share"] is not None:
            y = self._at(sid, (day if isinstance(day, dt.date) else dt.date.fromisoformat(str(day)[:10])) - dt.timedelta(1), before, hide)
            if y["share"] is not None and y["how"] == v["how"]:
                v["rise"] = v["share"] / max(y["share"], 1e-6)
        return v

    def _at(self, sid, day, live, hide):
        live = {s: v for s, v in (live or {}).items() if s not in hide}
        z, none = self.t.loc[sid] if sid in self.t.index else None, dict(cfs=None, low=None, high=None, figure=False, usual=None, share=None, share_low=None, share_high=None, rise=None, wade=None)
        i = self.own.get(sid)
        if i is not None and self.site[i] in live and live[self.site[i]] is not None:
            v = float(live[self.site[i]])
            u = float(np.exp(between(self.usual_g[i], place(day))))
            q = max(v, .01) / u
            return dict(none, cfs=v, low=v, high=v, how="measured", why=f"USGS gauge {self.site[i]} on this stretch", figure=True, usual=u, share=q, share_low=q, share_high=q, wade=v)
        if z is None:
            return dict(none, how="none", why="not a stretch of this map")
        if z.x == 1 or not np.isfinite(z.l):       # clay too: its share held on 67 of 100 days only at Vermont's gauges (steps/t28)
            return dict(none, how="none", why=WHY.get(z.get("w"), "no estimate here"))
        x = place(day)
        usual = z.l / 100 + between(np.array(self.j["shapes"][int(z.s)], float), x) / 100
        k, r, w = self.news(day, live)
        me = np.array([[z.y, z.o, z.a / 100, z.t / 10, z.p / 100, z.get("v", 0)]], float)
        near = np.sort(miles(me[0, 0], me[0, 1], self.g[k, 0], self.g[k, 1])) if len(k) else np.array([])
        reach = self.j["like"]["reach"]
        told = len(near) >= 3 and near[2] <= reach
        few = not told and len(near) > 0 and near[0] <= reach      # one or two (ice): enough for the share, with the widest range (steps/t26, t27)
        n = float(((self.like(me, self.g[k]) + self.j["like"]["mean"]) @ w)[0]) if told or few else 0.
        sq = np.exp(z.a / 100) / 2.589988
        size = int(np.searchsorted(self.j["sq_mi"], sq, "right"))
        season = 1 if 12 <= int(np.floor(x + .5)) % 24 < 20 else 0
        water = 0 if n < self.j["water"][0] else 2 if n > self.j["water"][1] else 1
        lo, hi = (self.j["range"] if told else self.j["still"])[int(z.k)][size][season][water if told else 1]
        v = float(np.exp(usual + n))
        least = float(z.f) / 100 if "f" in z else 0.
        v, lo, hi = max(v, least), max(v * lo, least), max(v * hi, least)
        t = self.j.get("test") or {}             # the creeks under 15 sq mi stand their own test
        good = lambda q: (q or {}).get("gauges", 0) >= 8 and ((q or {}).get("within50") or 0) >= 60
        figure = bool(good(t) and (sq >= 15 or good(t.get("small"))))
        why = f"from {len(k)} live gauge{'s' * (len(k) > 1)}, the nearest {near[0]:.0f} mi" if told or few else "the usual flow for the date: no live gauges near"
        part, t = dict(usual=float(np.exp(usual)), wade=hi), self.j.get("wade")
        if t:                                    # for the words about wading only: the wider of two tops (tools/flow_model/train.py wade())
            top = t["top"][int(z.get("c", 0))][int(np.searchsorted(t["sq_mi"], sq, "right"))][season][water if told else 1]
            part["wade"] = max(hi, float(np.exp(usual + n)) * top)
        t = self.j.get("share")
        if (told or few) and t:
            a, b = t["range"][int(np.searchsorted(t["sq_mi"], sq, "right"))][season][0 if n < t["water"][0] else 2 if n > t["water"][1] else 1][int(np.searchsorted(t["third"], near[2], "right")) if told else -1]
            q = float(np.exp(n))
            part.update(share=q, share_low=q * a, share_high=q * b)
        return {**none, **dict(cfs=v, low=lo, high=hi, how="estimated", why=why, figure=figure), **part}
