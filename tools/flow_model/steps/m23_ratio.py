"""how sure today's flow is AS A SHARE OF THE CREEK'S USUAL (the live score reads that, not cfs): the miss of the news alone at hidden gauges whose usual is known; 80 days in 100 inside, by drainage, season, low/usual/high water and how far the nearest live gauges are -> out/ratio.json. Told on rivers left out"""
import os,sys,json; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import pandas as pd
use=live&opn; G=np.flatnonzero(opn&(NEAR14<=150)&(np.isfinite(Q).sum(1)>300)); N=np.array(Parallel(3)(delayed(news)(i,use) for i in G)); rg=np.random.default_rng(0); O=[]
for a,i in enumerate(G):
    e=Z[i]-N[a]; t=np.flatnonzero(np.isfinite(e)&(Z[i]>-20)); t=rg.choice(t,min(600,len(t)),replace=False); d=np.hypot(*(XY[rows]-XY[rows[i]]).T); d=np.sort(d[use&(r[rows]!=r[rows[i]])]); O.append(pd.DataFrame(dict(i=i,e=e[t],nw=N[a][t],mo=mo[t],mi=z["km2"][rows[i]]/2.59,d3=d[2],riv=r[rows[i]],map=z["map"][rows[i]])))
D=pd.concat(O,ignore_index=True); D["z"]=np.digitize(D.mi,[15,100]); D["s"]=D.mo.isin([7,8,9,10]).astype(int); D["wt"]=np.where(D.nw<-.25,0,np.where(D.nw>.25,2,1)); D["far"]=np.digitize(D.d3,[25,50]); D["w"]=1/D.groupby("i").i.transform("size"); C=["z","s","wt","far"]
def fit(d):
    y=np.log(np.abs(d.e)+.03); A=lambda q:np.stack([np.ones(len(q))]+[(q[c]==v).values.astype(float) for c in C for v in range(1,3 if c!="s" else 2)],1); W=np.sqrt(d.w.values); X_=A(d)*W[:,None]; b=np.linalg.solve(X_.T@X_+1e-3*np.eye(X_.shape[1]),X_.T@(y*W)); s=np.exp(A(d)@b); qs={}
    for k in range(3): v=(d.wt==k).values; u=(d.e.values/s)[v]; w=d.w.values[v]; o=np.argsort(u); c=np.cumsum(w[o])/w.sum(); qs[k]=(u[o][np.searchsorted(c,.1)],u[o][np.searchsorted(c,.9)])
    return lambda q:(lambda s_:(np.array([qs[k][0] for k in q.wt])*s_,np.array([qs[k][1] for k in q.wt])*s_))(np.exp(A(q)@b))
u=np.unique(D.riv); fo=dict(zip(rg.permutation(u),np.arange(len(u))%8)); f_=D.riv.map(fo).values; ins=np.zeros(len(D),bool); wd=np.zeros(len(D))
for k in range(8): lo,hi=fit(D[f_!=k])(D[f_==k]); e=D.e.values[f_==k]; ins[f_==k]=(e>=lo)&(e<=hi); wd[f_==k]=hi-lo
D["ins"]=ins; D["wd"]=wd; sh=lambda d:f"{100*np.average(d.ins,weights=d.w):.0f} ({d.i.nunique()}, x{np.exp(d.wd.median()):.1f})"; print("inside: all",sh(D)); 
for c,nm_ in (("z",["<15","15-100",">100"]),("s",["rest","Jul-Oct"]),("wt",["low","usual","high"]),("far",["third gauge <25 mi","25-50",">50"])): print(" ",{nm_[k]:sh(D[D[c]==k]) for k in range(len(nm_)) if (D[c]==k).any()})
print("  maps",{m:sh(D[D["map"]==m]) for m in sorted(D["map"].unique()) if m}); print("  Jackson Nov-Mar",sh(D[(D["map"]=="jackson")&~D.mo.isin([4,5,6,7,8,9,10])]))
F_=fit(D); T_=[[[[ [round(float(np.exp(v[0])),2) for v in F_(pd.DataFrame(dict(z=[a],s=[b],wt=[c],far=[d])))] for d in range(3)] for c in range(3)] for b in range(2)] for a in range(3)]; json.dump(dict(range=T_,sq_mi=[15,100],water=[-.25,.25],third=[25,50],order="[drainage][0 rest of the year, 1 July-October][low, usual, high water][third live gauge under 25 mi, 25-50, farther] -> low and high end as factors on the share"),open("out/ratio.json","w")); print(T_[0][1],T_[2][1])

W_={}      # a map with 8 gauges or more where fewer than 80 of 100 lie inside: the range drawn out by a power
lo,hi=F_(D); e=D.e.values
for m in sorted(D["map"].unique()):
    k=(D["map"]==m).values; f=1.
    if not m or D.i[k].nunique()<8: continue
    ins_=lambda f:100*np.average((e[k]>=lo[k]*f)&(e[k]<=hi[k]*f),weights=D.w.values[k])
    a=ins_(1.)
    while f<4 and ins_(f)<80: f+=.05
    W_[m]=dict(inside=int(a),wide=round(f,2),gauges=int(D.i[k].nunique()))
json.dump(W_,open("out/wide_share.json","w")); print({m:v for m,v in W_.items() if v["wide"]>1})
