"""Reclamation Hydromet daily series (usbr.gov/pn-bin) that RISE does not carry: canal takes, a few river stations and the
Oregon Cascades' storage dams (inventory rows ID-13c79952, WY-ca5daf15, WY-fa62408d, OR-cb2ef4c7).

usbr.gov's robots.txt disallows /pn-bin for every agent and names none of Claude's; the user chose to read such sources
(2026-12-29). One request per state per build: _shared/flow/hydromet_daily.csv.gz (station, param, date, value; qd, qu
and qc in cfs, af in acre-feet). Stored only; no rule or score reads it.

  python3 hydromet.py <out_dir> ID WY OR     standalone (tests)
"""
import io, os, sys
from datetime import date
import pandas as pd
import netfetch

URL = "https://www.usbr.gov/pn-bin/daily.pl"
FIRST = "2011-01-01"
SERIES = {      # state -> station_param codes (Jackson Lake, Palisades and Jackson Hole rivers; Clear Lake, Whychus Cr)
    "WY": ["jck qd", "jck qu", "jck af", "jksy qd", "alpy qd", "grey qd", "flgy qd", "pcky qd", "bfky qd"],
    "ID": ["pal af", "pali qd", "plci qc"],
    "OR": ["was qd", "was af", "sqso qd"],
}


def parse(text):
    """The CSV reply (DateTime, one column per code) as rows station, param, date, value; empty readings left out."""
    t = pd.read_csv(io.StringIO(text))
    if not len(t.columns) or t.columns[0] != "DateTime":
        raise netfetch.FetchError(f"no table in the Hydromet reply: {text[:80]!r}")
    t = t.melt("DateTime", var_name="code", value_name="value").dropna(subset=["value"])
    st = t.code.str.split("_", n=1, expand=True).reindex(columns=[0, 1])
    return pd.DataFrame(dict(station=st[0], param=st[1], date=t.DateTime, value=pd.to_numeric(t.value, errors="coerce")))


def fetch(codes):
    r = netfetch.get(URL, params=dict(list=",".join(codes), format="csv", start=FIRST, end=date.today().isoformat()),
                     headers=netfetch.UA, timeout=120)
    if not r.ok:
        raise netfetch.FetchError(f"HTTP {r.status_code} from {URL}")
    return parse(r.text).to_dict("records")


def records(out_dir, states):
    """02b_download_flow.py's hook. A state whose request fails keeps the earlier file's rows."""
    want = [s for s in SERIES if s in states]
    if not want:
        return
    os.makedirs(out_dir, exist_ok=True)
    f = f"{out_dir}/hydromet_daily.csv.gz"
    new = []
    for s in want:
        try:
            new += netfetch.last_good(f"hydromet-{s}", lambda s=s: fetch(SERIES[s]), f"Reclamation Hydromet ({s})")
        except RuntimeError as e:
            print(f"Hydromet {s}: none ({str(e)[:80]})")
    if not new:
        return
    old = [pd.read_csv(f)] if os.path.exists(f) else []
    out = pd.concat(old + [pd.DataFrame(new)], ignore_index=True)
    out = out.drop_duplicates(["station", "param", "date"], keep="last").sort_values(["station", "param", "date"])
    out.to_csv(f + ".tmp", index=False, compression="gzip")
    os.replace(f + ".tmp", f)
    print(f"Hydromet daily values {len(out)}, {out.station.nunique()} stations, to {out.date.max()} -> hydromet_daily.csv.gz")


if __name__ == "__main__":
    nc = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "netcache")     # (no config here)
    os.makedirs(nc, exist_ok=True)
    netfetch._dir = lambda: nc
    records(sys.argv[1], sys.argv[2:])
