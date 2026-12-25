"""coverage_matrix.py's list of known gaps: a gap that is not on it stops a build, a settled one comes off, none is added."""
import csv, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/audit/scripts")
import coverage_matrix as cm


def test_list():
    with tempfile.TemporaryDirectory() as d:
        cm.KNOWN = f"{d}/known.csv"
        assert cm.read_known() is None
        a, b, c = ("row", "CA-1"), ("row", "VT-2"), ("cell", "la/CA/flow")
        cm.write_known({a, b, c}, cm.NAMES)
        assert cm.read_known() == {a, b, c}
        cm.write_known({a, ("row", "CA-new")}, cm.NAMES)           # b and c are settled; the new gap is not taken in
        assert cm.read_known() == {a}
        try:
            cm.write_known(set(), cm.NAMES[:1])                    # one map's run says nothing of the others' gaps
        except SystemExit:
            pass
        else:
            raise AssertionError("a run of one map shrank the list")
        assert cm.read_known() == {a}


def test_listed():
    """Every row on the kept list is a row of the inventory, once."""
    k = list(csv.DictReader(open(f"{ROOT}/data/coverage_known.csv", newline="", encoding="utf-8")))
    ids = {r["id"] for r in csv.DictReader(open(f"{ROOT}/data/agency_inventory.csv", newline="", encoding="utf-8"))}
    keys = [(r["what"], r["key"]) for r in k]
    assert len(set(keys)) == len(keys) and all(w in ("row", "cell") for w, _ in keys)
    assert not [x for w, x in keys if w == "row" and x not in ids]


if __name__ == "__main__":
    test_list(); test_listed()
    print("coverage_known: ok")
