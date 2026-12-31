"""The flow and the temperature measured at West Virginia's springs, by the state's geological survey: springs.py's table for the state.

    python tools/wvsprings.py <folder> [--stop N]    the survey's list and each spring's page go into the folder, what it lacks of them (one
                                                     request at a time, N pages at the most), and from them data/wv_springs.csv.gz

"Springs of West Virginia" (West Virginia Geological and Economic Survey; 1,204 springs, inventory row WV-e81a4c72) has a page a spring
with every measurement the survey found in print: discharge (gpm or cfs) and temperature with their dates, from 1925 to the 1980s, by the
USGS and the survey. The pages may be reproduced "if acknowledgement is given". A spring is written with: its number, place, county, rock,
q (the median of its measured flows, cfs), n (days it was measured on), lo, hi, late (the median of the July-October ones), temp_f (median),
nt, first and last (years). Many springs bear their owner's name: no name is kept. Run by hand; the list has not changed in years.
West Virginia DEP's list (springs.py) gives one flow a spring, undated: of the 51 springs of Lexington's map on both and measured here on two
days or more, DEP's is the most ever measured at 21 and the median at 11 (Davis Spring: 320 cfs there; 10 to 438 here, 15 in late summer)."""
import csv, gzip, html, io, os, re, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/data/wv_springs.csv.gz"
SITE = "https://www.wvgs.wvnet.edu/springs"
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
COLS = ["id", "lat", "lon", "county", "rock", "q", "n", "lo", "hi", "late", "temp_f", "nt", "first", "last"]
GPM = 448.831
PAUSE = 1.5


def analyses(page):
    """A spring's page: [(date, kind, value, unit)] of its table of analyses."""
    i, out = page.find("Physical and/or Chemical Analysis Info: "), []
    for r in re.findall(r'<tr class="(?:odd|even)">(.*?)</tr>', page[i:] if i >= 0 else "", re.S):
        c = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        if len(c) == 7:
            try:
                out.append((c[1], c[3], float(c[5].replace(",", "")), c[4]))
            except ValueError:
                pass
    return out


def _mid(v):
    v = sorted(v)
    return (v[len(v) // 2] + v[(len(v) - 1) // 2]) / 2 if v else None


def _year(d):
    m = re.search(r"(\d{4})$", d)
    return int(m.group(1)) if m else None


def summary(rows):
    """q, n, lo, hi, late, temp_f, nt, first, last of a spring's analyses. The same day's flow stands there twice, in gpm and in cfs or
    from two reports: one a day, its middle. A flow of nothing is a dry spring, and counts."""
    day, temp = {}, {}
    for d, kind, v, sign in rows:
        if kind.startswith("Discharge") and v >= 0 and not sign:
            day.setdefault(d, []).append(v if "cfs" in kind else v / GPM)
        elif kind.startswith("Temperature"):
            f = v if "degrees F" in kind else v * 9 / 5 + 32
            if 33 <= f <= 130:
                temp.setdefault(d, []).append(f)
    q = {d: _mid(v) for d, v in day.items()}
    late = [v for d, v in q.items() if re.match(r"(7|8|9|10)/", d)]
    years = [y for y in map(_year, list(q) + list(temp)) if y]
    r = lambda x, k=4: "" if x is None else float(f"{x:.{k}g}")
    return dict(q=r(_mid(list(q.values()))), n=len(q), lo=r(min(q.values(), default=None)), hi=r(max(q.values(), default=None)), late=r(_mid(late)),
                temp_f=r(_mid([_mid(v) for v in temp.values()])), nt=len(temp), first=min(years, default=""), last=max(years, default=""))


def table(listed, page):
    """The rows of COLS; page(id): the spring's page, None where it wasn't read"""
    for s in listed:
        p = page(s["Spring ID"])
        if p is None:
            continue
        yield dict(id=s["Spring ID"], lat=round(float(s["Latitude(NAD83)"]), 5), lon=round(float(s["Longitude(NAD83)"]), 5), county=s["County"],
                   rock=s["Rocktype(s)"], **summary(analyses(p)))


def main(folder, stop=10 ** 6):
    import requests
    os.makedirs(f"{folder}/detail", exist_ok=True)
    f = f"{folder}/springs.csv"
    if not os.path.exists(f):
        r = requests.get(SITE, params=dict(RECS=1000, handler="Csv"), headers=UA, timeout=120)
        r.raise_for_status()
        open(f, "wb").write(r.content)
    listed = list(csv.DictReader(io.open(f, encoding="utf-8-sig")))
    at = lambda i: f"{folder}/detail/{i}.html"
    asked = bad = 0
    for s in listed:
        i = s["Spring ID"]
        if os.path.exists(at(i)) or asked >= stop:
            continue
        asked += 1
        try:
            r = requests.get(f"{SITE}/WVSpringDetails", params=dict(ID=i), headers=UA, timeout=60)
        except requests.RequestException:
            bad += 1
            time.sleep(20)
            if bad > 5:
                break
            continue
        if r.status_code in (401, 403, 429):                    # refused: stop, no second way around it
            print("refused:", r.status_code)
            break
        if r.ok and "WV Spring Details" in r.text:
            open(at(i), "w").write(r.text)
        time.sleep(PAUSE)
    rows = list(table(listed, lambda i: open(at(i)).read() if os.path.exists(at(i)) else None))
    with gzip.GzipFile(OUT, "wb", mtime=0) as g:
        w = csv.DictWriter(t := io.TextIOWrapper(g, encoding="utf-8", newline=""), COLS)
        w.writeheader()
        w.writerows(rows)
        t.flush()
    print(f"{len(rows):,} of {len(listed):,} springs read, {sum(r['n'] > 0 for r in rows)} with a measured flow, "
          f"{sum(r['nt'] > 0 for r in rows)} with a temperature -> {OUT}")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(a[0], int(a[1]) if len(a) > 1 else 10 ** 6)
