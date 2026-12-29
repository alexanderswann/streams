"""the stream types with each change to the springs' figures, on the built map (run in <root>/scripts)"""
import importlib.util,sys,os,numpy as np,pandas as pd; sys.path.insert(0,"."); sys.dont_write_bytecode=True
sp_=importlib.util.spec_from_file_location("facts12","12b_facts.py"); F=importlib.util.module_from_spec(sp_); src=open("12b_facts.py").read(); 
exec(compile(src.split('if __name__ == "__main__":')[0],"12b_facts.py","exec"),F.__dict__)
import springs,streamtype,re
from config import AREA_STATES,CRS
g=F.reaches(); mi=g.length/streamtype.MI
def wv_old():
    s=springs._rows(springs.WV_KARST,"springs-wv-karst","WV",page=1000); q=pd.to_numeric(s.ft3_sec,errors="coerce"); return pd.DataFrame(dict(name=s.Spring,q=q.where(q>0),n=1,temp=np.nan,lon=s.lon,lat=s.lat,who="West Virginia DEP"))
new=dict(springs.READERS); out={}
def run(k,rd):
    springs.READERS=rd; sp=springs.read(AREA_STATES,CRS,g.total_bounds); out[k]=F.types(g,sp); return out[k]
run("before",dict(new,WV=wv_old)); run("WV out",new)
if len(sys.argv)>1: import json; exec(open(sys.argv[1]).read())
a=out["before"]
for k,b in out.items():
    if k=="before": continue
    ch=(a.type!=b.type)|(a.sure!=b.sure); t=a.type!=b.type; print(k,"| change type",int(t.sum()),"stretches",round(mi[t.values].sum(),1),"mi | only sure/likely",int((ch&~t).sum())); print(pd.crosstab(a.type[t],b.type[t]).to_string()); fa,fb=((x.share>=streamtype.SPR_FED)&(x.cfs>=.1) for x in (a,b)); print("cards that tell of springs' flow:",int(fa.sum()),"->",int(fb.sum()))
i=10747
if i<len(g): print(g.name[i],{k:(b.type[i],b.why[i],round(float(b.cfs[i]),1)) for k,b in out.items()})
m=g.base.eq("Mossy Creek"); print(pd.DataFrame({k:b[m].cfs for k,b in out.items()}).describe().loc[["min","50%","max"]].to_string())
pd.to_pickle(out,"/private/tmp/claude-501/s/802880871435/scratchpad/t4out/types.pkl")
