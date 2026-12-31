"""do gauges whose days run alike deserve more weight? The kernel with one more likeness: the days' spread (known at the live gauges, estimated on the creek: out/t21.npz), rock and soil let-through, clay, slope of land; and MACH's gauges that still run as live ones. Hidden rivers, own usual known: the day's part alone"""
import sys; sys.path.insert(0,"code"); sys.argv=["x"]; import e1_daily as E; from e1_daily import *; import pandas as pd,time
t=np.load("out/t21.npz"); assert len(t["S"])==len(rows); S,est=np.log(t["S"][:,12:20]).mean(1),t["est"][:,12:20].mean(1); S=np.where(np.isfinite(S),S,np.nanmedian(S)); est=np.where(np.isfinite(est),est,np.nanmedian(est))
gt=pd.read_csv("out/g.csv",dtype={"site":str}).drop_duplicates("site").set_index("site"); act=gt.active.reindex(z["site"][rows].astype(str)).fillna(0).values==1; late=np.isfinite(Q[-1100:]).sum(1)>300; live2=live|(act&late); print("live gauges",(live&opn).sum(),"with MACH's that still run",(live2&opn).sum())
G=np.flatnonzero(opn&(z["map"][rows]!="")&(np.isfinite(Q).sum(1)>1000)); mp=z["map"][rows][G]; west=np.isin(mp,["jackson","la","s_sierra","feather_yuba","shasta_lassen","or_cascades"]); L0=list(E.LIKE); f=lambda c:E._f(c)[rows]
def one(i,use,like,sp):
    v=S.copy(); v[i]=est[i]; E.LIKE=L0+like+([(v,sp)] if sp else []); o=news(i,use); E.LIKE=L0; return o
def show(P,s,c): e=np.minimum(abs(P[s]-Z[G[s]]),1.5)[:,SEA[c]]; w=[100*np.nanmean(np.nanmean(right(P[s],Z[G[s]],b)[:,SEA[c]],1)) for b in(.25,.5)]; return f"{np.nanmean(np.nanmean(e,1)):.4f} {w[0]:.1f}/{w[1]:.1f}"
u,u2=live&opn,live2&opn; lp=lambda c,w:[(np.log(np.maximum(f(c),1e-3)),w)]
C={"now":(u,[],0),"+ MACH live":(u2,[],0),"spread .5":(u2,[],.5),"spread 1":(u2,[],1.),"spread 2":(u2,[],2.),"let-through 2":(u2,lp("perm",2.),0),"let-through 5":(u2,lp("perm",5.),0),"clay 20":(u2,[(f("clay"),20.)],0),"clay 60":(u2,[(f("clay"),60.)],0),"wetness 300":(u2,[(f("wetindex"),300.)],0)}
t0=time.time(); k0=G
for n_,(us,li,sp) in C.items():
    P=np.array(Parallel(3)(delayed(one)(i,us,li,sp) for i in k0)); print(f"{n_:16s}"+" | ".join(f"{a} {show(P,s,'Jul-Oct')} AJ {show(P,s,'Apr-Jun').split()[0]}" for a,s in (("east",~west),("west",west),("Vermont",mp=="central_vt"),("Lexington",mp=="lexington_va"),("Jackson",mp=="jackson"))),round(time.time()-t0),"s",flush=True)
