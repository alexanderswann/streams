"""what a change in the dams does to a map's data: gauges' marks, stretches below dams, those with a river's gauge. regcmp.py <site> <site> <map>"""
import json,sys
a,b,m=sys.argv[1:4]; mi=json.load(open(f"out/mi_{m}.json")); A="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
sys.path.insert(0,"/Users/mac/Fishing/.claude/worktrees/live-score-gaps-da149c/scripts"); import todaylive as tl
def rd(s):
    t=open(f"{s}/{m}/today_data.js").read(); T=json.JSONDecoder().raw_decode(t,t.index("{"))[0]; F=[tl.ALPHA.index(c)%8 for c in T["cols"]["f"]]; rv={}
    for q in T["rv"]:
        v=0
        for x in q[1].split(","): v+=int(x,36); rv[v]=q[0]
    return T,F,rv
(Ta,Fa,ra),(Tb,Fb,rb)=rd(a),rd(b); ga,gb=({g[0]:g[4] for g in T["g"]} for T in (Ta,Tb)); print(m,"gauges whose mark changes",{s:(ga[s],gb.get(s)) for s in ga if ga[s]!=gb.get(s)})
H=lambda F:{i for i,f in enumerate(F) if f&4}; ha,hb=H(Fa),H(Fb); M=lambda S:round(sum(mi[i] for i in S),1); new=hb-ha; print("miles below dams",M(ha),"->",M(hb),"| gone",M(ha-hb),"| new",M(new),"of them with a gauge of their own",M({i for i in new if str(i) in Tb["own"]}),"or on the river",M({i for i in new if i in rb}),{rb[i] for i in new if i in rb})
