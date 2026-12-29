"""small creeks (<13 km2 = 5 sq mi) without their river: how good is the late-summer level from (own) its own features, (below) the next stretch below of 3x the drainage and 5+ sq mi, per sq mi, and blends; and with its segment's figures taken from the near stretches (nearseg) as if it had none"""
from uf import *; import uf
G=pd.read_csv("F.csv",dtype={"site_no":str},low_memory=False); S=pd.read_csv("hand.csv",dtype={"site":str},low_memory=False); U=np.load("usual.npy"); S["km2"]=S.ka.where(S.ka>0,S.area); nG=len(G); A=pd.concat([G,S],ignore_index=True); cv=pd.read_pickle("cv.pkl"); f10=np.r_[cv["f10"],cv["f10h"]]; low=cv["low"]; w=np.r_[np.clip(G.yrs.fillna(1).values/10,.3,1.),np.clip(S.n.values/8,.15,.8)*np.where(S.old.fillna(False).astype(bool),.7,1)]
B=pd.read_csv("below.csv",low_memory=False); B["km2"]=B.area; N=pd.read_csv("nearseg.csv").set_index("i"); sc=pd.concat([pd.read_csv("sc.csv"),pd.read_csv("sc_lexington_va.csv")]).drop_duplicates("comid").set_index("comid"); uf.SCT=sc; X,nm=feats(A); XB,_=feats(B); A2=A.copy()
for c in N.columns:
    if c in A2 and c!="near_mi": A2[c]=N[c].reindex(A2.index).where(N[c].reindex(A2.index).notna(),A2[c]).values
XN,_=feats(A2); C=A.copy(); C["v2km2"]=C.km2*999; XM,_=feats(C)      # XM: no segment at all, as 36 % of Lexington's stretches now
k=np.isfinite(low); O=dict(own=np.full(len(A),np.nan)); [O.__setitem__(q,np.full(len(A),np.nan)) for q in ("below","near","none")]
def one(f):
    tr=k&(f10!=f); te=np.flatnonzero(f10==f); m=fit(X[tr],low[tr],w[tr]); jb=np.flatnonzero(np.isin(B.i.values,te)); return te,m.predict(X[te]),m.predict(XN[te]),m.predict(XM[te]),B.i.values[jb],m.predict(XB[jb])
for te,a,b,c,ib,d in Parallel(4)(delayed(one)(f) for f in range(10)): O["own"][te],O["near"][te],O["none"][te]=a,b,c; O["below"][ib]=d
np.savez("small2.npz",**O); mi=A.km2.values/2.59; WE=A["map"].isin(["jackson","or_cascades","shasta_lassen","feather_yuba","s_sierra","la"]).values; R=[]
for nmE,mk in (("East",~WE),("Lexington",(A["map"]=="lexington_va").values),("West",WE)):
    for a,b in ((0,1),(1,2.5),(2.5,5),(5,25)):
        q=mk&(mi>=a)&(mi<b)&k&np.isfinite(O["below"]); r=dict(where=nmE,sq_mi=f"{a}-{b}",n=int(q.sum()))
        for t in ("own","near","none","below"): e=(O[t]-low)[q]; r[t]=f"x{np.exp(np.median(abs(e))):.2f} ({np.exp(np.median(e)):.2f})"
        for v in (.25,.5,.75): e=((1-v)*O["own"]+v*O["below"]-low)[q]; r[f"mix {v}"]=f"x{np.exp(np.median(abs(e))):.2f} ({np.exp(np.median(e)):.2f})"
        e=(.5*O["near"]+.5*O["below"]-low)[q]; r["near+below"]=f"x{np.exp(np.median(abs(e))):.2f} ({np.exp(np.median(e)):.2f})"; r["measured cfs/sq mi"]=round(float(np.exp(np.median(low[q]))*2.59),3); R.append(r)
print("typical times off (and its lean: over 1 = too high)"); print(pd.DataFrame(R).to_string(index=False))
