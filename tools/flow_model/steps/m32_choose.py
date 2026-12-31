"""which usual flow each map ships, by PASS-LINE.md's rule on the open rivers, each hidden: the new one, unless it is worse than the one before by more than .03 (mean miss, a river's share at a time) on creeks under 25 sq mi, on limestone, or at the gauges in July to October (5 places or more). Then with a third of the one before, then the middle of the two, whichever passes first; else the one before stands -> out/choice.json, and K in out/m3.npz is what ships (K_new the new one)"""
import sys,json; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
import glob; K,QQ=np.full((n,24),np.nan),np.full((n,2),np.nan)
for f_ in glob.glob("out/m3_[0-3].npz"): q_=np.load(f_); K[q_["i"]]=q_["y"]; QQ[q_["i"]]=q_["q"]
q=dict(Q=QQ); old=load(["old"])["old"]; f=lambda c:X[:,nm.index(c)]; ln=list(z["lnames"]); carb=np.fmax(np.nan_to_num(f("carbresid")),100*np.nan_to_num(L[:,ln.index("carb_ws")])); mi=z["km2"]/2.59; mp=z["map"]; b=op&np.isfinite(K).all(1)&np.isfinite(old).all(1); lo=lambda P:P[:,12:20].min(1); VD=json.load(open("out/verdict.json")) if __import__("os").path.exists("out/verdict.json") else {}; C={}; ship=K.copy(); KS=[K]      # three random splits: one draw of the rivers must not decide (m31.sh: splits 11 and 12)
for sd in ("11","12"):
    y=np.full((n,24),np.nan)
    for f_ in glob.glob(f"out/m3s{sd}_[0-3].npz"): v_=np.load(f_); y[v_["i"]]=v_["y"]
    KS.append(y)
print("splits, places in each:",[int(np.isfinite(k_).all(1).sum()) for k_ in KS])
def miss(e,s): u,i,c=np.unique(r[s],return_inverse=True,return_counts=True); return float(np.average(e[s],weights=1/c[i]))
for m in sorted(set(mp)-{""}):
    s=b&(mp==m); w=[]; row={}
    for t,v,e in (("low flow, under 25 sq mi",s&np.isfinite(low)&(mi<25),lambda P:np.minimum(abs(lo(P)-low),1.5)),("low flow, limestone",s&np.isfinite(low)&(carb>=20),lambda P:np.minimum(abs(lo(P)-low),1.5)),("gauges, July-October",s&have,lambda P:np.minimum(abs(P-T),1.5)[:,12:20].mean(1))):
        if v.sum()<5: row[t]=dict(places=int(v.sum())); continue
        o,k,h=miss(e(old),v),np.mean([miss(e(k_),v&np.isfinite(k_).all(1)) for k_ in KS]),np.mean([miss(e((k_+old)/2),v&np.isfinite(k_).all(1)) for k_ in KS]); d3=np.mean([miss(e((2*k_+old)/3),v&np.isfinite(k_).all(1)) for k_ in KS]); row[t]=dict(places=int(v.sum()),before=round(o,3),new=round(float(k),3),third=round(float(d3),3),half=round(float(h),3)); w+=[t] if k>o+.03 else []
    ok_=lambda c:all(v[c]<=v["before"]+.03 for v in row.values() if c in v); C[m]=dict(usual=next((c for c in ("new","third","half") if ok_(c)),"before"),worse=w,**row); print(f"{m:14s}",C[m]["usual"],"|"," | ".join(f"{t}: {v['places']} places "+(f"{v['before']:.3f} -> {v['new']:.3f} (a third of the old {v['third']:.3f}, half {v['half']:.3f})" if "new" in v else "") for t,v in row.items()))
    if m in VD: C[m].update(usual=VD[m]["usual"],verdict=VD[m]["why"]); w=C[m]["usual"]!="new"      # what the closed rivers said stands over the open ones
    if w: i=np.flatnonzero((mp==m)&np.isfinite(old).all(1)&np.isfinite(K).all(1)); o_=dict(before=1.,half=.5,third=1/3,new=0.)[C[m]["usual"]]; ship[i]=(1-o_)*K[i]+o_*old[i]
json.dump(C,open("out/choice.json","w"),indent=1); q["K_new"],q["K"]=K,ship; np.savez_compressed("out/m3.npz",**q)
