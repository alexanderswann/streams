"""Tennessee's trout streams by law (Tenn. Comp. R. & Regs. 0400-40-04, use classifications for surface waters): the rule's basin
tables, read at Cornell's Legal Information Institute (rules are public; the pages are asked for by our own name), as data/tn_trout_streams.csv:
the streams with an X under TS (trout stream) or NRTS (naturally reproducing trout stream), their stretch in the rule's words, and the
NHD subbasins (HUC8, as a pattern) of the basin the table is for. Run by hand when the rule changes: python tools/tn_use_classes.py"""
import csv, datetime, html, os, re, sys, time
import requests
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
URL = "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-0400-40-04-.{}"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "tn_trout_streams.csv")
BASINS = {"03": ("Obion-Forked Deer River", "080102"), "04": ("Western Valley Tennessee River", "0604000[145]"), "05": ("Duck River", "0604000[23]"),
          "07": ("Lower Tennessee River", "0602|0603|0315"), "08": ("Upper Tennessee River", "0601020[1-4]"), "09": ("Clinch River", "0601020[5-8]"),
          "10": ("French Broad River", "0601010[5-8]"), "11": ("Holston River", "0601010[1-4]"), "12": ("Lower Cumberland River", "051302|0511"),
          "13": ("Upper Cumberland River", "051301"), "14": ("Barren River", "05110002")}


def rows(page):
    """The table rows of one basin's page: dicts of its own column heads."""
    head = None
    for tr in re.findall(r"(?is)<tr.*?</tr>", page):
        c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)]
        if "STREAM" in [x.upper() for x in c]:
            head = [x.upper() for x in c]
        elif head and len(c) == len(head):
            yield dict(zip(head, c))


def tidy(x):
    """The scan's slips in the stretches: "Mile 0 0 to Ongin", "Mile 30 0 to 49 7"."""
    x = re.sub(r"(?i)\bongin\b", "Origin", x)
    return re.sub(r"(?<=\d) (?=\d\b)", ".", x) if re.match(r"(?i)mile", x) else x


if __name__ == "__main__":
    out = []
    for sec, (basin, hu) in BASINS.items():
        if len(sys.argv) > 1:       # pages kept before
            page = open(os.path.join(sys.argv[1], f"tn{sec}")).read()
        else:
            r = requests.get(URL.format(sec), headers=UA, timeout=60)
            r.raise_for_status()
            page = r.text
            time.sleep(3)
        got = list(rows(page))
        assert len(got) > 10, f"section .{sec}: {len(got)} rows, the page has changed"
        for r in got:
            if r.get("TS") or r.get("NRTS"):
                out.append((r["STREAM"], tidy(r["DESCRIPTION"]), "NRTS" if r.get("NRTS") else "TS", basin, hu, f"0400-40-04-.{sec}", datetime.date.today().isoformat()))
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("stream", "stretch", "use", "basin", "hu8", "rule", "read"))
        w.writerows(out)
    print(len(out), "streams", {k: sum(x[2] == k for x in out) for k in ("TS", "NRTS")})
