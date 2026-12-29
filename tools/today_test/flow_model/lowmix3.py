import sys,types,os; sys.dont_write_bytecode=True; m="lexington_va"; os.environ["AREA"]=m; sys.path.insert(0,"/Users/mac/Fishing/.claude/worktrees/live-score-30104f/scripts")
c=types.ModuleType("config"); c.__getattr__=lambda k:{"CRS":5070,"REGIONS":{},"SHARED":"","AREA":m}.get(k,(lambda *a,**q:"")); sys.modules["config"]=c
import handflow as h,pandas as pd,numpy as np,warnings; warnings.filterwarnings("ignore")
for m in ("lexington_va","central_pa","w_nc","n_georgia","se_pa","smokies","central_vt"):
    q=pd.read_csv(f"../sm10/lowq_{m}.csv",dtype={"site":str},low_memory=False); q=q[q.use&~q.old].reset_index(drop=True); q["c1"]=h.hidden(q,"place",here=True)
    near=np.full(len(q),np.inf)      # how far in size (ln) the nearest other place on the same river line is
    for p,g in q[q.path.notna()].groupby("path"):
        a=np.log(g.ka.values.astype(float)); D=abs(a[:,None]-a[None]); np.fill_diagonal(D,np.inf); near[g.index]=D.min(1)
    q["near"]=near; q[["site","kind","sid","ka","est","ours","c1","near","n"]].to_csv(f"lowmix1_{m}.csv",index=False); print(m,len(q),np.isfinite(near).sum(),flush=True)
