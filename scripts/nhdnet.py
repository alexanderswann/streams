"""Where a water goes on beyond our lines, by NHD's own network (the flow table in NHD's packages): the next different name below a line of
NHD. nextwater.py asks it where the map ends before the creek does ("Flows into French Broad River, off this map")."""
import numpy as np, pandas as pd, shapely
from waternames import channel_key as key

BUILT = (336, 420, 428)      # ditches and canals, underground conduits, pipelines: a stream goes on by them only where it has no other way
AROUND = 0.6                 # degrees around the map that NHD's lines are read for (about 35 mi): the mouths of the rivers that leave it
NEAR_M = 60.0                # a reach's line of NHD lies this near (200 ft)
STEPS = 4000                 # lines gone down at the most


class Network:
    """NHD's stream lines and their flow table in and around a map. bounds: the map's (w, s, e, n); hu4: the packages' units."""

    def __init__(self, bounds, hu4, crs):
        import geopandas as gpd, pyogrio
        from gnisnames import hu4_gpkg
        box = (bounds[0] - AROUND, bounds[1] - AROUND, bounds[2] + AROUND, bounds[3] + AROUND)
        lines, flow = [], []
        for h in hu4:
            p = hu4_gpkg(h)
            d = pyogrio.read_dataframe(p, layer="NHDFlowline", bbox=box, columns=["permanent_identifier", "gnis_name", "ftype"])
            lines.append(d.to_crs(crs))
            flow.append(pyogrio.read_dataframe(p, layer="NHDFlow", read_geometry=False, columns=["from_permanent_identifier", "to_permanent_identifier"]))
        d = gpd.GeoDataFrame(pd.concat(lines, ignore_index=True), crs=crs).drop_duplicates("permanent_identifier").reset_index(drop=True)
        self.name = [n if isinstance(n, str) else None for n in d.gnis_name]
        self.built = d.ftype.isin(BUILT).to_numpy()
        self.geom = shapely.force_2d(d.geometry.values)
        at = {q: i for i, q in enumerate(d.permanent_identifier)}
        self.down = {}
        for f in flow:
            a, b = f.from_permanent_identifier.map(at), f.to_permanent_identifier.map(at)
            ok = (a.notna() & b.notna()).to_numpy()
            for i, j in zip(a[ok].astype(int), b[ok].astype(int)):
                if i != j and j not in self.down.setdefault(i, []):
                    self.down[i].append(j)
        self.tree = shapely.STRtree(self.geom)
        self._memo = {}

    def line(self, geom, name):
        """The line of NHD a reach lies on: the nearest to its middle within NEAR_M, of its own name where it has one; -1 where none."""
        p = shapely.line_interpolate_point(geom, 0.5, normalized=True)
        near = self.tree.query(p, predicate="dwithin", distance=NEAR_M)
        if isinstance(name, str):
            near = [i for i in near if self.name[i] and key(self.name[i]) == key(name)]
        return min(near, key=lambda i: self.geom[i].distance(p)) if len(near) else -1

    def onward(self, i, skip=lambda n: False):
        """(the next different name below line i, the point where that water is met), or (None, None). skip: names that are passed over."""
        if i in self._memo:
            return self._memo[i]
        own, seen, at, out = self.name[i] and key(self.name[i]), {i}, [i], (None, None)
        while at and len(seen) < STEPS:
            nxt = [j for q in at for j in self.down.get(q, []) if j not in seen]
            nxt = list(dict.fromkeys(nxt))
            seen.update(nxt)
            if not nxt:
                break
            mine = [j for j in nxt if own and self.name[j] and key(self.name[j]) == own]
            if mine:                                # the creek itself goes on
                at = mine
                continue
            nxt = [j for j in nxt if not self.built[j]] or nxt
            other = [j for j in nxt if self.name[j] and not skip(self.name[j])]
            if other:
                out = self.name[other[0]], shapely.Point(shapely.get_coordinates(self.geom[other[0]])[0])
                break
            at = nxt
        self._memo[i] = out
        return out


def network(bounds, hu4, crs):
    """The Network around a map, or None with a NOTE where NHD's packages can't be had (the cards then say what our own lines tell)."""
    try:
        return Network(bounds, hu4, crs)
    except Exception as e:                   # noqa: BLE001
        print(f"NOTE: NHD's network not read ({e}); the cards of creeks that leave the map don't say where they go", flush=True)
        return None
