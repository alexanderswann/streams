"""NatureServe Explorer's fish of the United States, by state: each species' rank (S1 critically imperiled ... S5 secure, SX gone, SNA not
native or not ranked) and whether it is native there, into data/natureserve_fish.csv.gz (inventory row US-9b23aecb; an open JSON service
that answers a POST alone). Read by audit/scripts/native_trout.py, which holds the score's table of the trout native to each state against
it. Run by hand, once a year: python tools/natureserve.py
"""
import csv, gzip, io, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://explorer.natureserve.org/api/data/speciesSearch"
OUT = f"{ROOT}/data/natureserve_fish.csv.gz"
AGENT = "stream-map-research/0.1 (automated reader; academic)"
COLS = ["species", "name", "global_rank", "esa", "state", "state_rank", "native"]


def question(page, size=100):
    return dict(criteriaType="species", textCriteria=[], statusCriteria=[], locationCriteria=[], recordSubtypeCriteria=[],
                pagingOptions=dict(page=page, recordsPerPage=size), speciesTaxonomyCriteria=[
                    dict(paramType="scientificTaxonomy", level="CLASS", scientificTaxonomy="Actinopterygii", kingdom="Animalia")])


def rows(results):
    """One row a species and state of the United States; a species with none there is left out."""
    for r in results:
        for n in r.get("nations") or []:
            if n.get("nationCode") != "US":
                continue
            for s in n.get("subnations") or []:
                yield [r["scientificName"], r.get("primaryCommonName") or "", r.get("roundedGRank") or "", (r.get("speciesGlobal") or {}).get("usesaCode") or "",
                       s["subnationCode"], s.get("roundedSRank") or "", {(True, False): "native", (False, True): "exotic", (True, True): "both"}.get(
                           (bool(s.get("native")), bool(s.get("exotic"))), "")]


def main():
    import requests
    out, page, pages = [], 0, 1
    while page < pages:
        q = requests.post(URL, json=question(page), headers={"User-Agent": AGENT}, timeout=90)
        q.raise_for_status()
        d = q.json()
        pages = d["resultsSummary"]["totalPages"]
        out += rows(d["results"])
        page += 1
        time.sleep(1.5)
    out.sort()
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(COLS)
    w.writerows(out)
    with open(OUT + ".tmp", "wb") as f:
        f.write(gzip.compress(b.getvalue().encode(), mtime=0))
    os.replace(OUT + ".tmp", OUT)
    print(f"{pages} pages, {len({r[0] for r in out}):,} fish with a rank in a state, {len(out):,} rows -> {OUT}")


if __name__ == "__main__":
    sys.exit(main())
