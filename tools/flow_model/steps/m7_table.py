"""the official table on the open rivers: days within 25 and 50 % by season and size, before (RESULTS-11 regrown without the closed rivers, x the page's weighing of the gauges) and after (the whole map filled with the river hidden, what flows in goes on: t20_sum.py)"""
import json,os,sys; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import e1_daily as E; K=np.load("out/m3.npz")["K"].copy(); K0=K.copy()
CH=json.load(open("out/choice.json"))
for m in MAPS:
    if CH[m]["usual"]=="before": print(m,"keeps the usual flow it had before"); continue
    q=np.load(f"out/t20_{m}.npz"); K[q["i"]]=q["along"]; K0[q["i"]]=q["y"]
box=np.min([z["d_"+m] for m in MAPS],0)[rows]<=0; old=load(["old"])["old"]; idx=np.flatnonzero(box&opn&np.isfinite(K[rows]).all(1)&np.isfinite(old[rows]).all(1)&(np.isfinite(Q).sum(1)>300)); use=live&opn; N=np.array(Parallel(3)(delayed(news)(i,use) for i in idx)); L0=E.LIKE
def page(i): E.LIKE=[]; o=news(i,use,reach=100); E.LIKE=L0; return o
N0=np.array([page(i) for i in idx]); u=lambda P:onday(P[rows[idx]])+la[rows[idx]][:,None]; F={"before":u(old)+N0,"after, own estimate":u(K0)+N,"after":u(K)+N,"own usual":u(T)+N}; print("days since Oct 2010"); table(F,Q,idx,list(F))
rn=np.random.default_rng(0)
for m in MAPS:
    s=np.flatnonzero(z["d_"+m][rows[idx]]<=0); J=SEA["Jul-Oct"]; a=np.nanmean(right(F["after"][s],Q[idx[s]],.5)[:,J],1); b=np.nanmean(right(F["before"][s],Q[idx[s]],.5)[:,J],1); rv=r[rows[idx[s]]]; u_=np.unique(rv); g_=[np.flatnonzero(rv==x) for x in u_]; dr=[np.concatenate([g_[j] for j in rn.integers(0,len(u_),len(u_))]) for _ in range(1000)]; print(m,"Jul-Oct within 50 %, rivers drawn again: after",np.percentile([100*a[d].mean() for d in dr],[10,90]).round(0),"| better than before in",round(100*np.mean([a[d].mean()>b[d].mean() for d in dr])),"of 100")
