"""Pennsylvania's Chapter 93 rules newer than DEP's designated-use layer (troutdata._pa_rules, data/seed/padep/
ch93_rules.csv): the streams a final rule names take its use, by DEP's stream code or through the "Designated Class A"
features of DEP's existing-use layer joined to them; no other stream does; a layer that holds the rule already, an
unread stream layer or an empty one changes nothing. Then the list itself: 98 entries of 56 Pa.B. 4034, codes of five
digits, HQ-CWF from a lower use. Run: .venv/bin/python tests/test_pa_rules.py  (no network; nothing is written)."""
import os, sys
os.environ["AREA"] = "central_vt"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
os.chdir(sys.path[0])
import pandas as pd, geopandas as gpd, tempfile
from shapely.geometry import LineString as L
import troutdata as t
from config import CRS

CWF, HQ, EV = "CWF(Cold Water Fishes)", "HQ-CWF(High Quality-Cold Water Fishes)", "EV(Exceptional Value Waters)"
KM = 1000.0
rules = os.path.join(tempfile.mkdtemp(prefix="pa_rules_"), "rules.csv")
pd.DataFrame([("9 Pa.B. 1", "2030-07-01", "Clear Run", "00001", "whole"), ("9 Pa.B. 1", "2030-07-01", "Long Creek", "00002", "part"),
              ("9 Pa.B. 1", "2030-07-01", "Silver Mill Run", "00004", "whole"),
              ("9 Pa.B. 1", "2030-07-01", "UNT 00003", "00003", "whole"), ("9 Pa.B. 1", "2030-07-01", "Off Map Run", "00009", "whole")],
             columns=["rule", "date", "stream", "code", "line"]).assign(was="CWF", now="HQ-CWF").to_csv(rules, index=False)
t.PA_RULES = rules


def lines(rows, cols):
    return gpd.GeoDataFrame([dict(zip(cols, r[:-1])) for r in rows], geometry=[r[-1] for r in rows], crs=CRS)


clear, unt = L([(0, 0), (0, 2 * KM)]), L([(5 * KM, 0), (5 * KM, KM)])
long_up, long_dn = L([(10 * KM, 0), (10 * KM, KM)]), L([(10 * KM, KM), (10 * KM, 4 * KM)])
branch = L([(10 * KM, 500), (11 * KM, 500)])           # joins Long Creek inside the rule's zone, not named by the rule
CODES = lines([(1, clear), (2, L([*long_up.coords, *long_dn.coords[1:]])), (3, unt),
               (4, L([(15 * KM, 0), (15 * KM, KM)]))], ["WRDS"])
C = lines([("Clear Run", CWF, clear),                                           # 0 named, its whole line
           (None, CWF, unt),                                                    # 1 unnamed, its whole line
           ("Long Creek", CWF, long_up),                                        # 2 the zone, by the existing-use layer
           ("Long Creek", CWF, long_dn),                                        # 3 below the zone
           (None, CWF, branch),                                                 # 4 the zone's own tributary
           ("Mill Run", CWF, L([(30, 0), (30, 1500)])),                         # 5 another stream beside Clear Run
           ("Clear Run", CWF, L([(0, 2 * KM), (3 * KM, 2 * KM)])),              # 6 a second Clear Run touching its mouth
           ("Clear Run", EV, L([(10, 0), (10, KM)])),                           # 7 ranks above the rule already
           ("Far Creek", CWF, L([(20 * KM, 0), (21 * KM, 0)])),                 # 8 Class A by the layer, in no rule
           ("Silvermill Run", CWF, L([(15 * KM, 0), (15 * KM, KM)]))],          # 9 the layer's spelling of a name
          ["GNIS_NAME", "USE_DESCRIPTION"])
A = "Designated Class A Wild Trout"
X = lines([("Long Creek", HQ, A, long_up), (None, HQ, A, branch), ("Far Creek", HQ, A, L([(20 * KM, 0), (21 * KM, 0)])),
           ("Long Creek", HQ, "Something else", long_dn)], ["GNIS_NAME", "USE_DESCRIPTION", "QUALIFIER"])
t._try = lambda key, url, **kw: CODES.copy()
r = t._pa_rules(C, X)
got = set(r.index[r.rule != ""])
assert got == {0, 1, 2, 4, 9}, got
assert (r.USE_DESCRIPTION[sorted(got)].str.match("HQ-CWF")).all() and r.USE_DESCRIPTION[7] == EV
assert set(r.rule[sorted(got)]) == {"9 Pa.B. 1, July 1, 2030"}
assert r.drop(columns="rule").loc[[3, 5, 6, 8]].equals(C.loc[[3, 5, 6, 8]])
print("the rule's streams only: ok")

held = C.assign(USE_DESCRIPTION=HQ)                    # DEP's layer holds the rule: nothing to add
assert (t._pa_rules(held, X).rule == "").all() and t._pa_rules(held, X).USE_DESCRIPTION.eq(HQ).all()
none = t._pa_rules(C, X.iloc[:0])                      # no existing-use layer: the whole streams by their codes
assert set(none.index[none.rule != ""]) == {0, 1, 9}
t._try = lambda key, url, **kw: t._EMPTY               # the stream layer can't be read: DEP's layer as it is
assert (t._pa_rules(C, X).rule == "").all() and t._pa_rules(C, X).USE_DESCRIPTION.equals(C.USE_DESCRIPTION)
assert len(t._pa_rules(C.iloc[:0], X)) == 0
print("held already, layers missing: ok")

d = pd.read_csv(os.path.join("..", "data", "seed", "padep", "ch93_rules.csv"), dtype=str)
assert len(d) == 104 and d.zone.str.startswith("tributary the rule names").sum() == 6
assert d.code.str.fullmatch(r"\d{5}").all() and set(d.now) == {"HQ-CWF"} and set(d.was) == {"CWF", "TSF", "WWF"}
assert set(d.line) == {"whole", "part"} and (d.line[d.zone.eq("Basin")] == "whole").all()
assert d.date.eq("2026-07-11").all() and not d.duplicated(["code", "zone"]).any()
print("the seed: ok")
