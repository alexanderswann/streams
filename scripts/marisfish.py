"""MARIS, the state fish agencies' survey records brought together until 2014 (USGS ScienceBase 54998234e4b08b255be64e6e, public
domain): 1.2 million rows of fish at 87,000 places in 24 states, 1916-2014. GBIF serves five of the states, with every place cut off at
0.01 degree and no creek named (gbiffish.CUT_OFF), so its trout stood within half a mile of a creek and counted for none. The database
itself says more (2026-12-29):
  - Pennsylvania's and New York's site number is the place itself ("40.344444_-77.642778"), and West Virginia's stands where the water's
    name belongs. Of 3,981 such places on our maps every one lies in the square its cut-off point stands for;
  - every state names the creek, so where one creek of that name runs through the square the sample was taken on it, to about half a mile.

samples(bounds): one row a place and day: state, who, water, year, lat, lon (NaN where only the square is known), sq_lat, sq_lon (the
printed corner: the square goes north and west of it), full (the sample took every fish), seen (fish seen from the bank), fish ({name:
number caught, None where the record gives none}). Lakes are left out: GBIF's copy tells of them. So are dead fish and anglers' (OUT).
The user downloads the file (www.sciencebase.gov refuses Claude's agents); it is read as it comes, in about 8 seconds."""
import re, zipfile
import pandas as pd
import surveyfiles

ITEM = "54998234e4b08b255be64e6e"
TABLE = "maris_master_text_tbl_{}_2014_12_22.txt"
# fish_info has no header line: its columns in the order of the metadata (checked: gear codes, ITIS numbers and dates fall where it says)
FISH = ("id jid state originator dataset water_id station_id join_id begin end target target_std species_id code itis_o itis_m sci_o sample "
        "gear gear_desc gear2 gear2_desc method catch weight").split()
WHO = {"PA": "PFBC", "NY": "NY DEC", "GA": "GA DNR", "SC": "SCDNR", "TN": "TWRA", "NJ": "NJDEP", "MD": "MD DNR", "WY": "WGFD", "VA": "VA DEQ", "WV": "WV DEP",
       "NC": "NCWRC"}
WHO_SET = {("NC", "35"): "NC DEQ"}           # (a state's other agency, by the data set)
AT = re.compile(r"^(-?\d+\.\d+)_(-?\d+\.\d+)$")            # latitude_longitude
AT_WV = re.compile(r"^(\d+\.\d+)-(\d+\.\d+)$")             # latitude-longitude, the west unsaid
OUT = re.compile(r"(?i)\bdead\b|dying|benthic|rod\b")       # a fish kill, an insect net's by-catch, a rod
SEEN = re.compile(r"(?i)visual")
NAMES = {"trouts": "trout species", "trout hybrid": "trout species", "mcconaughy rbt": "rainbow trout"}      # (its "trout hybrid" is the family)


def name(comm, tells_stocked):
    """A species as the maps write it. "(strain 2)" is MARIS's number for a state's code. "(domestic)" is a stocked fish only where the
    state has the wild one beside it (Pennsylvania): Tennessee's and New York's brook trout all carry it, as they have one code."""
    s = re.sub(r"\s*\(strain \d+\)", "", str(comm)).strip()
    stocked = bool(re.search(r"\(domestic\)", s))
    s = re.sub(r"\s*\(domestic\)", "", s).lower()
    if not s or re.search(r"unresolved|^no fish|^nan$", s):
        return None
    s = NAMES.get(s, s)
    s = re.sub(r"\s*\bhybrid$", "", s) if " x " in s else s
    s += " trout" if s.endswith("cutthroat") else ""
    return f"stocked {s}" if stocked and tells_stocked else s


def place(station_id, water, lat, lon):
    """The exact place a site's number (or West Virginia's water name) holds, where it lies in the square of the printed point; else NaNs."""
    m = AT.match(str(station_id))
    q = (float(m.group(1)), float(m.group(2))) if m else None
    m = None if q else AT_WV.match(str(water))
    q = (float(m.group(1)), -float(m.group(2))) if m else q
    return q if q and -1e-6 <= q[0] - lat <= 0.01 + 1e-6 and -0.01 - 1e-6 <= q[1] - lon <= 1e-6 else (float("nan"), float("nan"))


_KIND = {"ck": "Creek", "cr": "Creek", "creek": "Creek", "rn": "Run", "run": "Run", "r": "River", "river": "River", "br": "Branch", "branch": "Branch", "bk": "Brook",
         "fk": "Fork", "fork": "Fork", "fks": "Forks", "strm": "Stream", "hw": "Hollow"}
_SIZE = {"ltl": "Little", "little": "Little", "bg": "Big", "big": "Big"}
_SIDE = {"n": "North", "s": "South", "e": "East", "w": "West", "m": "Middle", "md": "Middle", "lf": "Left", "rt": "Right", "up": "Upper", "lw": "Lower", "fst": "First"}
_SIDE.update({v.lower(): v for v in list(_SIDE.values())})
_ARM = {"br": "Branch", "branch": "Branch", "fk": "Fork", "fork": "Fork", "prong": "Prong"}
_TWO = {f"{d}{a}": [d, w] for d in "nsew" for a, w in (("b", "br"), ("f", "fk"))}            # "Nb" the north branch, "Sf" the south fork
_WORD = {"sinn": "Sinnemahoning", "raystn": "Raystown", "frkstn": "Frankstown", "driftwd": "Driftwood", "stdng": "Standing", "stne": "Stone"}     # (its own short forms)


def pfbc_name(w):
    """A creek as Pennsylvania's list has it, the size and the branch behind the name, in the order and words of the maps: "Pine Ck Ltl" is
    Little Pine Creek, "Aughwick Ck Ltl S Br" the South Branch Little Aughwick Creek. Read as it stands, the little creek's trout go to
    the big one's card. Of 2,507 sites by a named creek 56 in 100 bore its name as printed, 96 so written (2026-12-29)."""
    q = [x for v in w.replace(",", " ").split() for x in _TWO.get(v.lower(), [v])]
    low = [x.lower() for x in q]
    at = next((k for k in range(1, len(q)) if low[k] in _KIND and k + 1 < len(q)), None)         # the kind of stream, with words behind it
    if at is None and len(q) > 1:            # ("Aughwick Ltl N Br", "Birch Island Ltl": no kind)
        at = next((k - 1 for k in range(1, len(q)) if low[k] in ("ltl", "bg") or low[k] in _SIDE and k + 1 < len(q) and low[k + 1] in _ARM), None)
    behind = low[at + 1:] if at is not None else []
    front = []
    while behind:
        x, *behind = behind
        if x in _SIZE:
            front.insert(0, _SIZE[x])
        elif x in _SIDE:
            arm = _ARM[behind.pop(0)] if behind and behind[0] in _ARM else "Branch" if _SIDE[x] in ("Left", "Right") else ""
            front.insert(0, f"{_SIDE[x]} {arm}".strip())
        elif len(behind) == 1 and behind[0] in _ARM and x not in _KIND:              # "Juniata R Raystn Br"
            front.insert(0, f"{_WORD.get(x, x.title())} {_ARM[behind.pop(0)]}")
        else:                                # (words this does not know: as it stands)
            front, at = [], None
            break
    base = q[:at + 1] if at is not None and front else q
    base = [_WORD.get(x.lower()) or {"ltl": "Little", "bg": "Big"}.get(x.lower()) or (_KIND.get(x.lower()) if k else None) or x for k, x in enumerate(base)]
    return " ".join([*front, *base])


def water_name(state, water, station):
    """The creek's name in a row: West Virginia's is in the station's ("Long Run at Mile Point 1.8 from mouth")."""
    w = str(station if state == "WV" else water)
    w = re.sub(r"(?i)[\s_]+at mile point\b.*$|_SiteRiverMile.*$|\s*\(.*?\)", "", w).strip()
    return "" if w.lower() in ("nan", "unnamed water") else pfbc_name(w) if state == "PA" else w


def _file():
    return surveyfiles.user_file("maris", ".zip") or surveyfiles.user_file(ITEM, ".zip")


def _read(z, table, **kw):
    with z.open(TABLE.format(table)) as f:
        return pd.read_csv(f, sep="|", dtype=str, encoding="latin-1", **kw)


COLS = ["state", "who", "water", "year", "lat", "lon", "sq_lat", "sq_lon", "full", "seen", "fish"]


def samples(bounds):
    """See the module doc; empty where the user's file is not there (a NOTE)."""
    p = _file()
    if not p:
        print(f"NOTE: MARIS is a file for the user to download (https://www.sciencebase.gov/catalog/item/{ITEM}); left out")
        return pd.DataFrame(columns=COLS)
    W, S, E, N = bounds
    with zipfile.ZipFile(p) as z:
        loc = _read(z, "location", usecols=["maris_join_id", "state", "dataset_id", "originator_station_id", "water_name", "station_name", "water_type", "lat", "lon"])
        loc = loc.assign(lat=pd.to_numeric(loc.lat, errors="coerce"), lon=pd.to_numeric(loc.lon, errors="coerce"))
        loc = loc[loc.lat.between(S - 0.01, N) & loc.lon.between(W, E + 0.01) & loc.water_type.eq("STREAM")]
        if not len(loc):
            return pd.DataFrame(columns=COLS)
        use = ["jid", "state", "dataset", "begin", "target_std", "species_id", "gear_desc", "catch"]
        f = _read(z, "fish_info", header=None, names=use, usecols=[FISH.index(c) for c in use])
        sp = _read(z, "fish_species_lookup", usecols=["maris_fishspecies_id", "comm_name"])
    num = lambda v: pd.to_numeric(v, errors="coerce")
    comm = dict(zip(num(sp.maris_fishspecies_id), sp.comm_name))
    has = f[["dataset", "species_id"]].drop_duplicates()
    plain = set(zip(has.dataset, num(has.species_id).map(comm)))            # (the names each data set uses)
    f = f[f.jid.isin(loc.maris_join_id)]
    f = f.assign(comm=num(f.species_id).map(comm), n=num(f["catch"]), gear_desc=f.gear_desc.fillna(""),
                 year=pd.to_datetime(f.begin.str.split(" ").str[0], errors="coerce", format="%m/%d/%Y").dt.year)
    f = f[f.comm.notna() & f.year.notna() & ~f.gear_desc.str.contains(OUT) & ~(f.n <= 0)]
    f = f.assign(name=[name(c, (d, re.sub(r"\s*\(domestic\)", "", str(c))) in plain) for c, d in zip(f.comm, f.dataset)])
    f = f[f.name.notna()]
    loc = loc.set_index("maris_join_id")
    rows = []
    for (jid, _, y), g in f.groupby(["jid", "begin", "year"], sort=True):
        q = loc.loc[jid]
        fish = {}
        for x, n in zip(g.name, g.n):
            fish[x] = None if pd.isna(n) or x in fish and fish[x] is None else int(n) + (fish.get(x) or 0)
        lat, lon = place(q.originator_station_id, q.water_name, q.lat, q.lon)
        rows.append((q.state, WHO_SET.get((q.state, q.dataset_id)) or WHO.get(q.state, f"{q.state} fish agency"), water_name(q.state, q.water_name, q.station_name),
                     int(y), lat, lon, q.lat, q.lon, bool(g.target_std.eq("ALL").all()), bool(g.gear_desc.str.contains(SEEN).all()), fish))
    return pd.DataFrame(rows, columns=COLS)
