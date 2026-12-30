"""The Chesapeake Bay watershed's stream fish samples, 25 agencies' brought together (USGS ScienceBase 606cdef4d34e670a7d5cfff1,
doi:10.5066/P9D6JU4X, public domain): 20,674 samples of the whole fish community, 1969-2019, with exact places. Among them are the
Pennsylvania Fish & Boat Commission's 2,754 of its unassessed waters, 2010-2018, which it serves nowhere else.

The file names no species: it gives numbers worked out from them, and our list called it "metrics only". But it counts the salmon family
(SALMNTAX the kinds, SALMPIND their share of the fish) and the native ones (NAT_), and the one member of the family native to the
Bay's streams is the brook trout. Held against the 1,237 samples whose species we have from elsewhere (2026-12-29): it says brook trout in
970 of the 976 that have them, and in none of the 261 that have none. Any other trout is "other trout": brown or rainbow, the file does not say which.

samples(bounds): one row a sample: who, water, year, lat, lon, kinds (how many kinds of fish), fish ({"brook trout": number, "other trout":
number}; a number None where the sample was not counted; empty where there was no trout). A HUC8 where USGS's list does not call
the brook trout native (the lowlands) can hide one among the "other trout", never the other way round.
A sample with no trout here is not one that found none: of 65 of the Susquehanna River Basin Commission's whose own list we hold, 11 had a
few trout this file leaves out of its numbers. So it is read for its finds alone (troutdata._cbay).
The user downloads the file (www.sciencebase.gov refuses Claude's agents)."""
import re
import pandas as pd
import surveyfiles

ITEM = "606cdef4d34e670a7d5cfff1"
WHO = {"PAFBC": "PFBC", "NYDEC": "NY DEC", "PADEP": "PA DEP", "WVDEP": "WV DEP", "WVDNR": "WVDNR", "MDOE": "MDE", "MDDNRFFP": "MD DNR", "MDDNRMBSS": "MD DNR",
       "INSTAR": "VCU", "NPS_SHEN": "Shenandoah NP", "VADEQ": "VA DEQ", "VADGIF_CWSS": "VA DWR", "VADGIF_WWSS": "VA DWR", "VADGIF_ShenSMB": "VA DWR",
       "SRBC": "SRBC", "EPA_EMAP": "EPA EMAP", "EPA_NRSA": "EPA NRSA", "USGS": "USGS", "USGS_Biodata": "USGS NAWQA"}
OTHER = "other trout"
COLS = ["who", "water", "year", "lat", "lon", "kinds", "fish"]


def trout(kinds, share, native, native_share, fish, native_fish):
    """{"brook trout": n, "other trout": n} of a sample by its numbers (SALMNTAX, SALMPIND, NAT_SALMNTAX, NAT_SALMPIND, ABUNDANCE, NAT_ABUNDANCE)."""
    if not kinds > 0:
        return {}
    count = lambda part, of: None if pd.isna(part) or pd.isna(of) else int(round(part * of / 100))
    all_, brook = count(share, fish), count(native_share, native_fish) if native > 0 else 0
    out = {"brook trout": brook} if native > 0 else {}
    if kinds > native:
        n = None if all_ is None or brook is None else all_ - brook
        out[OTHER] = n if n is None or n > 0 else None            # (a kind that is there, whose number the shares round away)
    return out


def water_name(w):
    w = re.sub(r"\s+", " ", "" if pd.isna(w) else str(w)).strip().title().replace("'S", "'s")
    return re.sub(r"\bUnt\b", "UNT", w)


def samples(bounds):
    """See the module doc; empty where the user's file is not there (a NOTE)."""
    p = surveyfiles.user_file("cbay_fish_community_metrics", "_data.csv") or surveyfiles.user_file(ITEM, "_data.csv")
    if not p:
        print(f"NOTE: the Chesapeake Bay fish samples are a file for the user to download (https://www.sciencebase.gov/catalog/item/{ITEM}); left out")
        return pd.DataFrame(columns=COLS)
    num = ["SALMNTAX", "SALMPIND", "NAT_SALMNTAX", "NAT_SALMPIND", "ABUNDANCE", "NAT_ABUNDANCE"]
    t = pd.read_csv(p, encoding="latin-1", low_memory=False, usecols=["COLL_GROUP", "SAMP_DATE", "WATER_NAME", "pt_X", "pt_Y", "RICHNESS", *num])
    W, S, E, N = bounds
    t = t[t.pt_Y.between(S, N) & t.pt_X.between(W, E)]
    t = t.assign(year=pd.to_datetime(t.SAMP_DATE, errors="coerce").dt.year, **{c: pd.to_numeric(t[c], errors="coerce") for c in ("RICHNESS", *num)})
    t = t[t.year.notna() & t.SALMNTAX.notna() & t.NAT_SALMNTAX.notna()]
    return pd.DataFrame(dict(who=[WHO.get(g) or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", g) for g in t.COLL_GROUP], water=t.WATER_NAME.map(water_name).to_numpy(), year=t.year.astype(int).to_numpy(),
                             lat=t.pt_Y.to_numpy(), lon=t.pt_X.to_numpy(), kinds=t.RICHNESS.fillna(0).astype(int).to_numpy(),
                             fish=[trout(*r) for r in t[num].itertuples(index=False, name=None)]), columns=COLS)
