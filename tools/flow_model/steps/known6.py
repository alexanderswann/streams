"""the frozen model's test block says 9 hidden gauges for Jackson; at 4 of them the usual flow this map keeps isn't known, they were judged by a flow it doesn't show (found Dec 31, 2026: m15_testblock.py). Put right in the finished file: 5 gauges, too few for a figure in cfs. argv: map, folder"""
import sys,json; m,f=sys.argv[1:3]; p=f"{f}/{m}_flow.json"; j=json.load(open(p))
if m=="jackson": j["test"].update(gauges=5,within50=64,open=dict(gauges=5,within50=64,within25=40),small=dict(gauges=1,within50=98),least=10.8); json.dump(j,open(p,"w"),separators=(",",":"))
t=j["test"]; print(m,"a figure in cfs" if t["gauges"]>=8 and t["within50"]>=60 else "a range alone",f"({t['within50']} of 100 July-October days within 50 % at {t['gauges']} hidden gauges)")
