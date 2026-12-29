import sys,types,os; sys.dont_write_bytecode=True; m="lexington_va"; os.environ["AREA"]=m; sys.path.insert(0,"/Users/mac/Fishing/.claude/worktrees/live-score-30104f/scripts")
c=types.ModuleType("config"); c.__getattr__=lambda k:{"CRS":5070,"REGIONS":{},"SHARED":"","AREA":m}.get(k,(lambda *a,**q:"")); sys.modules["config"]=c
import handflow as h,pandas as pd,numpy as np,warnings; warnings.filterwarnings("ignore")
for m in sys.argv[1:] or [m]:
    q=pd.read_csv(f"../sm10/lowq_{m}.csv",dtype={"site":str},low_memory=False); q=q[q.use&~q.old].reset_index(drop=True); q["c"]=h.hidden(q,"path"); q["est2"]=q.est; print(m,"places",len(q),q.kind.value_counts().to_dict())
    q[["site","kind","sid","ka","est","ours","c","n"]].to_csv(f"lowmix_{m}.csv",index=False)
