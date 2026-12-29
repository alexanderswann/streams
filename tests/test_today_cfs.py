"""The live card's flow in cfs (todaylive.flows): only on a map whose own hidden gauges pass, never below a dam or on a lake"""
import base64, gzip, json, os, sys, tempfile
sys.path.insert(0, f"{os.path.dirname(os.path.realpath(__file__))}/../scripts")
import todaylive as t

d = tempfile.mkdtemp()
f, a = f"{d}/x_flow.csv.gz.b64", f"{d}/x_flow.json"
rows = "sid,l,s,k,x,f\nc:s1,230,0,0,0,987\nc:s2,-250,0,1,0,0\nc:s3,400,0,0,1,500\nc:s4,300,0,0,0,0\n"          # s3: below a dam; s4: a lake's own water
open(f, "w").write(base64.b64encode(gzip.compress(rows.encode())).decode())


def got(test):
    j = dict(shapes=[[0] * 24], range=[[[[[.5, 2]] * 3] * 2] * 4] * 2, sq_mi=[5, 25, 100])
    json.dump(dict(j, **({"test": test} if test else {})), open(a, "w"))
    return t.flows(f, a, ["c:s1", "c:s2", "c:s3", None, "c:s4"], 4)


two = lambda s: [t.ALPHA.index(s[i]) * 90 + t.ALPHA.index(s[i + 1]) for i in range(0, len(s), 2)]
assert two(got(dict(gauges=64, within50=71))["ql"]) == [1230, 750, 0, 0, 0], "a level where there is one, none below a dam, for an unknown reach or on a lake"
assert got(dict(gauges=64, within50=71))["qf"] == {0: 9.8}, "what the springs above give at their least, rounded down, only where a figure is said"
assert got(None) == {}, "a map never tested says no cfs"
assert got(dict(gauges=14, within50=36)) == {}, "a map that fails its hidden gauges says no cfs"
assert got(dict(gauges=3, within50=90)) == {}, "too few hidden gauges prove nothing"
assert t.flows(f"{d}/none", a, [], 0) == {}
print("ok")
