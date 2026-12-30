"""The trout the score takes for native to a state (troutspecies.NATIVE), held against NatureServe Explorer's (audit/scripts/native_trout.py)."""
import os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [f"{R}/audit/scripts", f"{R}/scripts", f"{R}/tools"]
import native_trout as N, natureserve, troutspecies

assert [N.words(x) for x in ("Salvelinus fontinalis", "Oncorhynchus mykiss gairdneri", "Oncorhynchus mykiss pop. 13", "Oncorhynchus virginalis stomias",
                             "Salvelinus confluentus pop. 2", "Salmo trutta", "Esox niger", "Salvelinus fontinalisoides")] == \
    ["brook", "rainbow", "rainbow", "cutthroat", "bull", "brown", None, None]
# the service's own answer, one species: a row a state of the United States alone
got = list(natureserve.rows([dict(scientificName="Salvelinus fontinalis", primaryCommonName="Brook Trout", roundedGRank="G5", speciesGlobal=dict(usesaCode=None), nations=[
    dict(nationCode="US", subnations=[dict(subnationCode="TN", roundedSRank="S3", native=True, exotic=False), dict(subnationCode="WY", roundedSRank="SNA", native=False, exotic=True)]),
    dict(nationCode="CA", subnations=[dict(subnationCode="ON", roundedSRank="S5", native=True, exotic=False)])])]))
assert got == [["Salvelinus fontinalis", "Brook Trout", "G5", "", "TN", "S3", "native"], ["Salvelinus fontinalis", "Brook Trout", "G5", "", "WY", "SNA", "exotic"]], got
theirs = N.native()
assert "brook" in theirs["TN"] and "brook" not in theirs["WY"] and not any("brown" in v for v in theirs.values()) and "rainbow" not in theirs["VT"]
# what the comparison sees: a trout only ours, one only theirs; Idaho's rainbows are the redband; a lake's fish is left out
assert N.compare({"ID": ("cutthroat", "rbd", "bull")}, theirs) == [("ID", set(), set())]
assert N.compare({"WY": ("cutthroat", "brook")}, theirs) == [("WY", {"brook"}, set())]
assert N.compare({"NY": ("brook",)}, theirs) == [("NY", set(), set())] and "lake" in theirs["NY"]
d = {s: (a, b) for s, a, b in N.compare(troutspecies.NATIVE, theirs)}
assert not any(d[s][0] for s in ("CA", "OR", "WA", "ID", "WY", "MT", "PA", "NJ", "NY", "VT", "NH", "MA", "CT", "RI", "MD", "VA", "WV", "NC", "SC", "TN", "GA")), d
print("test_native_trout: ok")
