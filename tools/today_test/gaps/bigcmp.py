"""the "big water" words of a page against another's: miles and half-months lost or new.  bigcmp.py <root before> <root after> <map>"""
import sys,json,re
a,b,m=sys.argv[1:4]; mi=json.load(open(f"out/mi_{m}.json")); s=open(f"{a}/output/{m}/map3d_data.js").read(); P=[f["properties"] for f in json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"]]
def big(r):
    t=open(f"{r}/output/{m}/stream_map.html").read(); q=re.search(r"TODAY_BIG\s*=\s*(?=\[)",t).end(); L=json.JSONDecoder().raw_decode(t,q)[0]; o={}
    for bits,k,ids in L:
        v=0
        for d in ids.split(","): v+=int(d,36); o.setdefault(v,{})[k if k<2 else 9]=o.get(v,{}).get(k if k<2 else 9,0)|bits
    return o
A,B=big(a),big(b); W=lambda o,i:(o.get(i,{}).get(0,0)|o.get(i,{}).get(1,0)); Q=lambda o,i:W(o,i)|o.get(i,{}).get(9,0); n=lambda v:bin(v).count("1"); N=range(len(P))
print("big-water words, miles x half-months: before",round(sum(mi[i]*n(W(A,i)) for i in N)),"after",round(sum(mi[i]*n(W(B,i)) for i in N)),"| lost",round(sum(mi[i]*n(W(A,i)&~W(B,i)) for i in N),1),"new",round(sum(mi[i]*n(W(B,i)&~W(A,i)) for i in N),1),"| words or quiet line lost",round(sum(mi[i]*n(Q(A,i)&~Q(B,i)) for i in N),1))
L={}
for i in N:
    v=mi[i]*n(W(A,i)&~W(B,i))
    if v: k=P[i].get("n") or "(no name)"; L[k]=L.get(k,0)+v
print("  lost on:",{k:round(v,1) for k,v in sorted(L.items(),key=lambda q:-q[1])[:12]})
