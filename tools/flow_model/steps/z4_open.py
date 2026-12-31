"""the open rivers, each hidden (three splits), for the groups with fewer than 5 opened gauges (PASS-LINE-2.md): the late-summer low by the improved model, the Dec 30 version (z1) and the flow the pages had before; a river's share at a time, misses at most 1.5; then the same with the opened gauges in one pool"""
import sys,csv; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
old=load(["old"])["old"]; Pl=np.load("prod/places.npz"); names=list(Pl["names"]); rock=np.clip(np.maximum(np.nan_to_num(Pl["x"][:,names.index("carbresid")])/100,np.nan_to_num(Pl["carb"])),0,1); mi=z["km2"]/2.59; mp=z["map"].astype(str); key=lambda s,g_,m:(str(s),bool(g_),"" if g_ else str(m)); at={key(*k):i for i,k in enumerate(zip(z["site"],g,mp))}; N,D=[],[]
for t in ("","s11","s12"):
    K=np.full((n,24),np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); K[q["i"]]=q["y"]
    N.append(K); K=np.full((n,24),np.nan)
    for f in range(4):
        q=np.load(f"out/z1_{t or 's3'}_{f}.npz")
        for s,g_,m,y in zip(q["site"],q["gauge"],q["map"],q["y"]): K[at[key(s,g_,m)]]=y
    D.append(K)
lo=lambda P:P[:,12:20].min(1); E=lambda P:np.minimum(abs(lo(P)-low),1.5); A=np.mean([E(k) for k in N],0); B=np.mean([E(k) for k in D],0); C=E(old); rng=np.random.default_rng(0); BX={q["map"]:tuple(float(q[k]) for k in "wsen") for q in csv.DictReader(open("raw/boxes.csv"))}
def row(t,s,x,y,tx):
    s=s&np.isfinite(x)&np.isfinite(y); u,k=np.unique(r[s],return_inverse=True); c=np.bincount(k); a,b=np.bincount(k,x[s])/c,np.bincount(k,y[s])/c; j=rng.integers(0,len(u),(4000,len(u))); print(f"  {t:40s} {s.sum():4d} places on {len(u):3d} rivers | {tx} {a.mean():.3f}, improved {b.mean():.3f}, better in {100*np.mean((a-b)[j].mean(1)>0):.0f} of 100 -> {b.mean()<=a.mean()+.03}")
for m in ("central_vt","lexington_va"):
    v=op&(mp==m)&np.isfinite(low); print(f"\n{m}, open rivers")
    for t,s in (("all",v),("under 25 sq mi",v&(mi<25)),("limestone",v&(rock>=.2)),("gauges only, all",v&g),("gauges only, under 25 sq mi",v&g&(mi<25)),("gauges only, limestone",v&g&(rock>=.2))):
        if s.sum()>=3: row("1 against Dec 30's: "+t,s,B,A,"Dec 30's"); row("2 against the page before: "+t,s,C,A,"the page before")
