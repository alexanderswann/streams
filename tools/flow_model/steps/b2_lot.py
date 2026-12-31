"""the closed rivers: of the rivers with a natural gauge within 60 miles of a map's box a quarter, by lot, within each size class. Run once; never again (it refuses)."""
from common import *; import sys
OUT="/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/flow-model/closed_rivers.csv"
if os.path.exists(OUT): sys.exit("drawn already")
g=pd.read_csv("out/g.csv",dtype={"site":str}); g["late"]=(g.active==1)|(g.y1>=2012); rng=np.random.default_rng(20261230); O=[]
for m in ("central_vt","lexington_va","jackson"):
    r=g[g["d_"+m]<=60].copy(); R=r.groupby("river").agg(km2=("km2","median"),late=("late","sum"),box=("d_"+m,lambda v:int((v==0).sum()))); R["latebox"]=r[r["d_"+m]==0].groupby("river").late.sum(); R=R.fillna(0); R["size"]=size(R.km2); R["lot"]=rng.random(len(R)); R=R.sort_values("lot"); C=set()
    for s,v in R.groupby("size"): C|=set(v.index[:int(np.ceil(len(v)/4))])
    for need,col in ((3,"latebox"),(8,"late")):      # too few that ran since 2012: more by the same lot
        for i in R.index:
            if R.loc[list(C),col].sum()>=need: break
            if R.loc[i,col]>0: C.add(i)
    q=r[r.river.isin(C)].assign(map=m); O.append(q); print(m,"rivers",len(R),"closed",len(C),"| gauges",len(q),"ran since 2012",int(q.late.sum()),"in the box",int((q["d_"+m]==0).sum()),"of them since 2012",int((q.late&(q["d_"+m]==0)).sum()),"| by size, since 2012",q[q.late].groupby("size").size().to_dict())
o=pd.concat(O)[["map","site","name","river","km2","lat","lon","comid","late"]]; o.to_csv(OUT,index=False); o.to_csv("closed_rivers.csv",index=False)
