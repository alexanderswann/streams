import pandas as pd, numpy as np
d=pd.read_csv("out/t10.csv"); d["y"]=d.date.str[:4].astype(int); d["m"]=d.date.str[5:7].astype(int); bad=d.name.str.contains("hot sp|warm sp|huckleberry|polecat|swimming",case=False,na=False)|d.F.ge(80); print("hot springs' water left out",bad.sum()); d=d[~bad&(d.tw==0)&(d.y>=2000)].copy()
d["e"]=d.F-d.us; d["grp"]=d.n.fillna("site "+d.site); ev=d[d.y>=2023]; su=lambda x:x.m.isin([6,7,8,9])
print("train",len(d),d.grp.nunique(),"creeks; test 2023-26",len(ev),ev.i.nunique(),"stretches | now: off",round(ev.e.abs().mean(),2),"leans",round(-ev.e.mean(),2),"summer",round(ev.e[su(ev)].abs().mean(),2),"warm",(ev.F>=68).sum())
def X(x,v):
    s=np.sin(2*np.pi*(x.m-.5)/12); c=np.cos(2*np.pi*(x.m-.5)/12); o=np.ones(len(x)); a=np.log10(x.sq.clip(.05)); h=x.el/1000-2
    return np.c_[o,s,c] if v==1 else np.c_[o,s,c,a,h,a*c,h*c,(x.us-50)/10]
for v,n in ((1,"season only"),(2,"season, size, height, estimate")):
    p=pd.Series(0.,ev.index); q=pd.Series(0.,d.index)
    for g in d.grp.unique():
        t=d[d.grp!=g]; w=1/t.groupby("i").F.transform("size")**.5; A=X(t,v)*w.values[:,None]**.5; b=np.linalg.solve(A.T@A+np.eye(A.shape[1])*2,A.T@(t.e*w**.5).values); k=d.grp==g; q[k]=X(d[k],v)@b
    for nm,z in (("2023-26",ev),("all since 2000",d)):
        r=z.F-(z.us+q[z.index]); est=z.us+q[z.index]; h=z.F>=68; print(f"{n} | {nm}: {len(z)} readings, off {z.e.abs().mean():.2f} -> {r.abs().mean():.2f}; summer {z.e[su(z)].abs().mean():.2f} -> {r[su(z)].abs().mean():.2f}; leans {-r.mean():+.1f}; 68 F and more: {h.sum()}, warned from 66: {(est[h]>=66).sum()} (now {(z.us[h]>=66).sum()}), cool ones warned {(est[~h]>=66).sum()} of {(~h).sum()}")
