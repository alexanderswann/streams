"""do the springs measured above a place hold up its low flow? the measured usual low, the least day at gauges, against what the springs give at their least (floor1.py); and does the page's figure gain by the floor, the place's river hidden"""
import pandas as pd,numpy as np; C=pd.read_csv("g2.csv",dtype={"site":str},low_memory=False); F=pd.concat([pd.read_csv(f"../sm10/fl_{m}.csv").drop_duplicates("sid").rename(columns=dict(mi="smi")).assign(map=m) for m in ("lexington_va","central_pa","smokies","s_sierra")]); D=C.merge(F,on=["map","sid"],how="inner"); D["page"]=.5*(D.card+D.m_t_cv); G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False)
D["t"]=np.exp(D.est); D["pg"]=np.exp(D.page); sc=D.ka/D.area      # the reach's own drainage against the place's
pd.set_option("display.width",300)
for f in ("f3","f5","l3","q3"):
    for lo in (.5,1,3):
        k=D[(D[f]>=lo)]
        for far in (1.5,5,1e9):
            q=k[k.smi<=far]; 
            if len(q)<5: continue
            und=q.t<.9*q[f]; lift=q.pg<.9*q[f]; a=np.maximum(q.pg,q[f]); e=lambda v:round(float(np.exp(np.median(abs(np.log(v/q.t))))),2); u=q[lift]; ea=lambda v,u:round(float(np.exp(np.median(abs(np.log(v/u.t))))),2) if len(u) else None
            print(f"{f} {lo}+ cfs, nearest spring within {far:g} mi: places {len(q)} (rivers {q.g.nunique()}), measured low really under the floor {und.sum()} | figure under the floor {lift.sum()}; of these truth nearer the floor {(abs(np.log(u[f]/u.t))<abs(np.log(u.pg/u.t))).sum()}, times off {ea(u.pg,u)} -> {ea(u[f],u)} | all: {e(q.pg)} -> {e(a)}")
q=D[(D.f3>=.5)].assign(r=lambda d:d.t/d.f3).sort_values("r"); print(q[["map","site","name","kind","n","ka","t","card","pg","f3","f5","l3","q3","ns","smi","r"]].assign(card=np.exp(q.card)).round(2).to_string())
