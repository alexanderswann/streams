"""T3: each side arm and the river it belongs to, by place and the river's own size (from the arm's 'dq' text) -> out/arms_<map>.json {arm: river stretch}, in page order"""
import re, sys, json, numpy as np, pandas as pd
A=r"^a side channel of (.*?), which drains ([\d,.]+) sq mi beside it"; B=r"^a second outlet of ([^·]*?); it is scored on the size[^·]*?\(([\d,.]+) sq mi\)"
for m in sys.argv[1:] or ["lexington_va","jackson","central_vt"]:
    P=pd.read_pickle(f"packs/{m}.pkl").reset_index(drop=True); q=P.dq.fillna("").astype(str); hit=q.map(lambda t:re.search(A,t) or re.search(B,t)); arm=hit.notna()
    
    da=pd.to_numeric(P.a,errors="coerce").to_numpy()*0.386102; R=np.where((~arm)&(P.fl_w.ne("s")))[0]; k=np.cos(np.radians(P.y.mean()))*69.05
    pts=np.stack([P[c].to_numpy(float) for c in ("x0","y0","x1","y1","x","y")],1).reshape(-1,3,2)*[k,69.05]; out={}; far=[]; no=[]
    for i in np.where(arm)[0]:
        s=float(hit[i].group(2).replace(",","")); c=R[np.abs(da[R]/s-1)<=.03]
        if not len(c): no.append(i); continue
        d=np.sqrt(((pts[i][:,None,None,:]-pts[c][None,:,:,:].transpose(0,1,2,3))**2).sum(-1)).min((0,2)); j=c[d.argmin()]
        (out.__setitem__(int(i),int(j)) if d.min()<=1 else no.append(i)); far.append(d.min())
    json.dump(out,open(f"out/arms_{m}.json","w")); L=list(out); D=P.fl_w.eq("d")
    print(m,"arms",arm.sum(),"matched",len(out),"median/95% distance mi",np.round(np.nanpercentile(far,[50,95]),2),"unmatched mi",round(P.mi[no].sum(),1),"| river dammed:",sum(D[out[i]] for i in L),"arms",round(sum(P.mi[i] for i in L if D[out[i]]),1),"mi")
