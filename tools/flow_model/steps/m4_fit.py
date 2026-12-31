import json,numpy as np,pandas as pd; D=pd.read_pickle("out/m4_days.pkl"); D["sea2"]=D.mo.isin([7,8,9,10]).astype(int); D["sea4"]=D.mo.map({1:0,2:0,3:0,4:1,5:1,6:1,7:2,8:2,9:2,10:2,11:3,12:3}); SQ=[5,15,100]; D["size"]=np.searchsorted(SQ,D.mi,"right"); D["e"]=D.e.clip(-3,3)
SP=[float(x) for x in np.quantile(D.drop_duplicates("i").sp,[.25,.5,.75]).round(2)]; D["k"]=np.searchsorted(SP,D.sp,"right"); WT=[-.25,.25]; D["wt"]=np.searchsorted(WT,D.nw,"right")
D["w"]=1/D.groupby(["i","sea4"]).e.transform("size"); rc=D.drop_duplicates("i").groupby("riv").i.size(); D["w"]*=D.riv.map(1/rc)
C0=["k","size","sea2","wt"]
def fit(d):      # log of the typical miss, by sums of effects; then the ends in units of it
    y=np.log(np.abs(d.e)+.03); cols=[np.ones(len(d))]+[(d[c]==v).values.astype(float) for c in C0 for v in range(1,D[c].max()+1)]+[((d.sea2==1)&(d.wt==v)).values.astype(float) for v in (0,2)]; A=np.stack(cols,1); W=np.sqrt(d.w.values); R=1e-3*np.eye(A.shape[1]); b=np.linalg.solve((A*W[:,None]).T@(A*W[:,None])+R,(A*W[:,None]).T@(y*W)); s=np.exp(A@b); q={}
    for a in (0,1):
        for t in range(3):
            v=((d.sea2==a)&(d.wt==t)).values; u=(d.e.values/s)[v]; w=d.w.values[v]; o=np.argsort(u); c=np.cumsum(w[o])/w.sum(); q[a,t]=(u[o][np.searchsorted(c,.10)],u[o][np.searchsorted(c,.90)])
    return b,q
def ends(b,q,k,size,a,t):
    x=[1.]+[float(k==v) for v in range(1,D.k.max()+1)]+[float(size==v) for v in range(1,D["size"].max()+1)]+[float(a==1)]+[float(t==v) for v in (1,2)]+[float(a==1 and t==v) for v in (0,2)]; s=np.exp(np.dot(x,b)); return float(np.exp(q[a,t][0]*s)),float(np.exp(q[a,t][1]*s))
def tab(d): b,q=fit(d); return [[[[ [round(min(ends(b,q,k,z,a,t)[0],.95),2),round(min(max(ends(b,q,k,z,a,t)[1],1.05),20),2)] for t in range(3)] for a in range(2)] for z in range(len(SQ)+1)] for k in range(len(SP)+1)]
R=np.random.default_rng(1).permutation(D.riv.unique()); fo=D.riv.map({x:i%10 for i,x in enumerate(R)}); ins=np.zeros(len(D),bool); wid=np.zeros(len(D))
for f in range(10):
    T=np.array(tab(D[fo!=f])); v=(fo==f).values; x=T[D.k[v],D["size"][v],D.sea2[v],D.wt[v]]; ins[v]=(np.exp(D.e[v])>=x[:,0])&(np.exp(D.e[v])<=x[:,1])|((D.o[v]<np.log(.1))&(D.o[v]-D.e[v]<np.log(.1))); wid[v]=x[:,1]/x[:,0]
D["ins"]=ins; D["wid"]=wid; sh=lambda d:f"{100*np.average(d.ins,weights=d.w):.0f} ({d.i.nunique()})"
print("inside of 100 on rivers left out: all",sh(D)); print("gauges",sh(D[D.src=="gauge"]),"visits",sh(D[D.src=="visit"]))
S4=["Jan-Mar","Apr-Jun","Jul-Oct","Nov-Dec"]; NZ=["<5","5-15","15-100",">100"]
for m in ["all","central_vt","jackson","lexington_va"]:
    d=D if m=="all" else D[D["map"]==m]; print(m,"| by season",{S4[a]:sh(d[d.sea4==a]) for a in range(4) if (d.sea4==a).any()},"| by size",{NZ[a]:sh(d[d["size"]==a]) for a in range(4) if (d["size"]==a).any()})
print("by season and size (all)",{(S4[a],NZ[b]):sh(D[(D.sea4==a)&(D["size"]==b)]) for a in range(4) for b in range(4) if D[(D.sea4==a)&(D["size"]==b)].i.nunique()>=8}); print("by sureness",{k:sh(D[D.k==k]) for k in range(len(SP)+1)},"by water",{k:sh(D[D.wt==k]) for k in range(3)}); print("width high/low, middle:",{NZ[a]:round(float(D.wid[(D["size"]==a)&(D.sea2==1)].median()),1) for a in range(4)},{k:round(float(D.wid[(D.k==k)&(D.sea2==1)].median()),1) for k in range(len(SP)+1)})
T=tab(D);  
# without live gauges: the usual flow alone
S_=D.copy(); S_["e"]=(S_.e+S_.nw).clip(-3,3); C0=["k","size","sea2"]
def fit0(d):
    y=np.log(np.abs(d.e)+.03); A=np.stack([np.ones(len(d))]+[(d[c]==v).values.astype(float) for c in C0 for v in range(1,D[c].max()+1)],1); W=np.sqrt(d.w.values); b=np.linalg.solve((A*W[:,None]).T@(A*W[:,None])+1e-3*np.eye(A.shape[1]),(A*W[:,None]).T@(y*W)); s=np.exp(A@b); q={}
    for a in (0,1): v=(d.sea2==a).values; u=(d.e.values/s)[v]; w=d.w.values[v]; o=np.argsort(u); c=np.cumsum(w[o])/w.sum(); q[a]=(u[o][np.searchsorted(c,.10)],u[o][np.searchsorted(c,.90)])
    return b,q
b,q=fit0(S_); still=[]
for k in range(len(SP)+1):
    still.append([])
    for z in range(len(SQ)+1):
        still[-1].append([])
        for a in range(2): x=[1.]+[float(k==v) for v in range(1,len(SP)+1)]+[float(z==v) for v in range(1,len(SQ)+1)]+[float(a==1)]; s=np.exp(np.dot(x,b)); e=[round(min(float(np.exp(q[a][0]*s)),.95),2),round(min(max(float(np.exp(q[a][1]*s)),1.05),20),2)]; still[-1][-1].append([e]*3)
_was=json.load(open("prod/range.json")); json.dump(dict(wade=_was["wade"],share=json.load(open("out/ratio.json")),range=T,still=still,sq_mi=SQ,water=WT,spread=SP,inside=round(float(np.average(D.ins,weights=D.w)),2)),open("prod/range.json","w")); print(SP); print("July-October, usual water:",[[T[k][z][1][1] for z in range(4)] for k in range(len(SP)+1)])
