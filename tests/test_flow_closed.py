"""One list of the gauges kept closed for a test nobody has opened: tools/flow_model/closed.py. Dec 31, 2026: three of Jackson's
stood in another session's test and four in trial fills, because each script took them out in its own way, from memory."""
import csv
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "flow_model")
sys.path.insert(0, HERE)
import closed  # noqa: E402


def stops(f, *a):
    try:
        f(*a)
    except SystemExit as e:
        return str(e)
    return ""


def test_a_closed_gauge_among_sites_stops_the_program():
    for s in sorted(closed.still())[:3]:
        assert s in stops(closed.guard, "a test", ["01234567", s])
    assert not stops(closed.guard, "a test", ["01234567"])


def test_out_says_which_rows_to_leave():
    for s in sorted(closed.still())[:1]:
        assert closed.out(["01234567", s]) == [False, True]


def test_the_learning_table_keeps_every_one_of_them_closed():
    z = np.load(f"{HERE}/places.npz")
    closed.guard("the learning table's open places", z["site"][~z["closed"]])


def test_whole_rivers_are_closed():
    z = np.load(f"{HERE}/places.npz")
    s = z["site"].astype(str)
    mine = np.isin(s, sorted(closed.still()))
    assert mine[np.isin(z["river"], np.unique(z["river"][mine]))].all()


def test_a_flow_table_with_one_as_a_live_gauge_stops(tmp_path):
    for m in {q["map"] for q in closed.rows()}:
        s = sorted(closed.still(m))[0]
        json.dump({"gauges": {s: [1], "01234567": [1]}}, open(tmp_path / f"{m}_flow.json", "w"))
        assert s in stops(closed.table, tmp_path, m)
        json.dump({"gauges": {"01234567": [1]}}, open(tmp_path / f"{m}_flow.json", "w"))
        assert not stops(closed.table, tmp_path, m)


def test_a_map_with_closed_gauges_is_filled_without_them():
    ask = lambda m: subprocess.run([sys.executable, f"{HERE}/closed.py", "hide", m], capture_output=True, text=True, check=True).stdout.strip()
    for m in ("jackson", "central_vt", "lexington_va"):
        assert ask(m) == ("--hide closed" if closed.still(m) else "")
    for f in ("last6.sh", "smoke.sh", "fill_page.sh"):
        t = open(f"{HERE}/steps/{f}").read()
        fills = re.findall(r"train\.py \$m [^|>]*", t)
        assert fills and all("${=HIDE}" in x for x in fills), f


def test_no_list_is_not_no_closed_gauge(tmp_path):
    was = closed.LIST
    try:
        closed.LIST = str(tmp_path / "empty.csv")
        open(closed.LIST, "w").close()
        assert "no list" in stops(closed.still)
    finally:
        closed.LIST = was


def lists():
    """the two lists of the draw: closed_rivers.csv as drawn, closed_rivers_2.csv the one that counted"""
    for f in ("closed_rivers.csv", "closed_rivers_2.csv"):
        with open(f"{HERE}/{f}", newline="") as h:
            yield f, list(csv.DictReader(h))


def every():
    with open(closed.LIST, newline="") as h:
        return {q["site"]: q for q in csv.DictReader(h)}


def test_every_place_of_the_draw_stands_in_the_list_with_its_reason():
    e = every()
    for f, r in lists():
        assert not {q["site"] for q in r} - set(e), f
    assert all(len(q["why"]) > 10 and "?" not in q["why"] for q in e.values())


def test_every_measuring_place_on_a_closed_rivers_number_is_closed():
    """Dec 31, 2026: the Gros Ventre at Kelly stood in the list, the same river at Zenith didn't"""
    still, e = closed.still(), every()
    for f, r in lists():
        for n in {(q["map"], q["river"]) for q in r if q["site"] in still}:
            assert not {q["site"] for q in r if (q["map"], q["river"]) == n} - still, (f, n)
    for n in {q["river"] for q in e.values() if not q["opened_on"]}:
        assert not [s for s, q in e.items() if q["river"] == n and q["opened_on"]], n
    if "13014500" in still:
        assert "13015000" in still


def test_what_left_the_closed_set_says_so():
    e = every()
    first, second = ({q["site"] for q in r} for _, r in lists())
    assert first - second == {"13018350", "13051500"}
    assert all(e[s]["opened_on"] and "accident" in e[s]["why"] for s in first - second)


def test_the_list_of_lost_warnings_never_reads_a_closed_gauge():
    """It quotes what the river's gauge reads; on Pacific Creek and the Gros Ventre that gauge is closed (Dec 31, 2026)"""
    t = open(f"{HERE}/steps/x8_lost.py").read()
    drop = t.index("SHUT=closed.still()")
    assert "if k not in SHUT}" in t[drop:drop + 120]
    assert drop < t.index("say=med[g]")
