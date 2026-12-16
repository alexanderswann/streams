"""Sacramento District (USACE) Water Control Data System hourly reservoir reports (2026-12-16, the agency-data inventory's
flow rows: SPK hourly/daily/monthly reports).

www.spk-wc.usace.army.mil/fcgi-bin/hourly.py?report=<code> is a text page with the last days of hourly readings at the
Corps' Sierra dams: pool elevation and storage, outflow stage and flow, and at some dams the river stations below them. It
is not the same record as CWMS or CDEC: Pine Flat's page carries the Kings River below North Fork (flow, stage, WATER
TEMPERATURE) and Mill Creek near Piedra (stage, flow), Englebright's only elevation, storage and average flow. The page
keeps only a few days, so each build appends what it finds: _shared/flow/spk_hourly.csv.gz (report, time, then the
columns as the page names them, one numeric column per heading token set in spk_columns.csv) is a growing record.

REPORTS are the Corps' codes for the dams inside the Sierra maps (Pine Flat, Englebright, Isabella, Terminus, Success).
robots.txt of the host disallows nothing; one GET per report per build.

  python3 spkreports.py <out_dir>      standalone (tests)
"""
import os, re, sys, io
import pandas as pd
import netfetch

URL = "https://www.spk-wc.usace.army.mil/fcgi-bin/hourly.py"
REPORTS = {"pnf": "Pine Flat", "eng": "Englebright", "isb": "Isabella", "trm": "Terminus", "scc": "Success"}
ROW = re.compile(r"^\s*(\d{2}[A-Z]{3}\d{4})\s+(\d{4})\s+(.*)$")


def parse(text):
    """(header lines, [(datetime, [values as floats or NaN])]) of the report's preformatted block."""
    head, rows = [], []
    for ln in text.splitlines():
        m = ROW.match(ln)
        if m:
            h = int(m.group(2)[:2]) % 24
            t = pd.to_datetime(m.group(1) + f"{h:02d}", format="%d%b%Y%H")
            t = (t + pd.Timedelta(days=int(m.group(2)[:2] == "24"))).isoformat()
            vals = [float(v) if re.fullmatch(r"-?\d+(\.\d+)?", v) else float("nan") for v in m.group(3).split()]
            rows.append((t, vals))
        elif not rows and ln.strip():
            head.append(ln.rstrip())
    return head, rows


def fetch(code):
    r = netfetch.get(URL, params={"report": code}, headers=netfetch.UA, timeout=60)
    if not r.ok:
        raise netfetch.FetchError(f"HTTP {r.status_code} from {URL}")
    m = re.search(r"<pre[^>]*>(.*?)</pre>", r.text, re.S | re.I)
    return parse(re.sub(r"<[^>]*>", "", m.group(1) if m else r.text))


def records(out_dir):
    """Appends the reports' current hourly rows to out_dir/spk_hourly.csv.gz (report, time, v1..vN); the headings go to
    spk_columns.csv. A failed report leaves the earlier record."""
    os.makedirs(out_dir, exist_ok=True)
    f = f"{out_dir}/spk_hourly.csv.gz"
    old = pd.read_csv(f, parse_dates=False) if os.path.exists(f) else pd.DataFrame(columns=["report", "time"])
    new, cols = [], []
    for code, name in REPORTS.items():
        try:
            head, rows = netfetch.last_good(f"spk-{code}", lambda c=code: fetch(c), f"USACE SPK {name} hourly report")
        except RuntimeError as e:
            print(f"SPK {name}: none ({str(e)[:80]})")
            continue
        cols.append(dict(report=code, name=name, headings=" / ".join(h.strip() for h in head[-6:])))
        for t, v in rows:
            new.append(dict(report=code, time=t, **{f"v{i + 1}": x for i, x in enumerate(v)}))
    if new:
        out = pd.concat([old, pd.DataFrame(new)], ignore_index=True).drop_duplicates(["report", "time"], keep="last")
        out.sort_values(["report", "time"]).to_csv(f + ".tmp", index=False, compression="gzip")
        os.replace(f + ".tmp", f)
        pd.DataFrame(cols).to_csv(f"{out_dir}/spk_columns.csv", index=False)
        print("SPK hourly rows", len(out), "| reports", out.report.nunique())


if __name__ == "__main__":
    nc = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "netcache")     # (no config here)
    os.makedirs(nc, exist_ok=True)
    netfetch._dir = lambda: nc
    records(sys.argv[1])
