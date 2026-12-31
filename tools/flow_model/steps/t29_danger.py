"""days on which wading was dangerous (real flow over 30 x sq mi^0.37 cfs, and 2.5 times the gauge's own usual or more) at hidden gauges: on how many does the figure x the top of its range reach that line, with the page's old range and with the new one? The figure is worked out with the whole river hidden. Water class as the page's: the neighbours' news over its own upper quarter for the season = high, under the lower quarter = low"""
import sys,json,io,gzip,base64; sys.path.insert(0,"code"); sys.argv=["x"]; from e1_daily import *; import pandas as pd
O=np.load("out/v6/places.npz"); m3=np.load("out/m3.npz"); K0,QQ=m3["K"],m3["Q"]; assert len(K0)==len(O["site"]); vi={s:i for i,s in enumerate(O["site"]) if O["gauge"][i]}; sid=z["site"][rows].astype(str); vr=np.array([vi.get(s,-1) for s in sid]); p6=np.load("out/v6/p.npz"); lnm=[str(x) for x in p6["lnames"]]; carb=p6["L"][:,lnm.index("carb_ws")]
K=np.where((vr>=0)[:,None],K0[np.maximum(vr,0)],np.nan); OLD=np.where((vr>=0)[:,None],O["old"][np.maximum(vr,0)][:,None] if O["old"].ndim==1 else O["old"][np.maximum(vr,0)],np.nan); OLD=np.where((vr>=0)[:,None],p6["old11"][np.maximum(vr,0)],np.nan); sp=np.where(vr>=0,(QQ[:,1]-QQ[:,0])[np.maximum(vr,0)],np.nan); mi=z["km2"][rows]/2.59; use=live&opn
G=np.flatnonzero(opn&(NEAR14<=150)&np.isfinite(K).all(1)&np.isfinite(sp)&(np.isfinite(Q).sum(1)>300)); line=30*mi**.37; dang=(Q>=np.log(line)[:,None])&(Z>=np.log(2.5)); G=G[dang[G].sum(1)>=3]; print("hidden gauges with 3 dangerous days or more:",len(G),"| under 5 sq mi",(mi[G]<5).sum(),"5-15",((mi[G]>=5)&(mi[G]<15)).sum(),"over 15",(mi[G]>=15).sum())
N=np.array(Parallel(3)(delayed(news)(i,use) for i in G))
import e1_daily as E
def pg(i): E.LIKE=[]; return news(i,use,reach=100)
N0=np.array(Parallel(3)(delayed(pg)(i) for i in G))
def wk(N_):      # the neighbours' standing in its own season
    o=np.full(N_.shape,1); 
    for c in ([12,1,2],[3,4,5],[6,7,8],[9,10,11]):
        t=np.isin(mo,c); a,b=np.nanpercentile(N_[:,t],[25,75],axis=1); o[:,t]=np.where(N_[:,t]<=a[:,None],0,np.where(N_[:,t]>=b[:,None],2,1))
    return o
J=np.isin(np.round(hx).astype(int)%24,range(12,20)).astype(int)
def tops(R,k,size,w): T_=np.array(R["range"])[...,1]; s=np.searchsorted(R["sq_mi"],size,"right"); return T_[k[:,None],s[:,None],J[None],w]
new=json.load(open("out/page/central_vt_flow.json")); base=json.load(open("prod/range.json")); old={m:json.load(open(f"out/page_4ae/{m}_flow.json")) for m in ("central_vt","jackson","lexington_va")}
lime=(np.where(vr>=0,carb[np.maximum(vr,0)],0)>=.3).astype(int); kn=np.searchsorted(base["spread"],sp,"right"); uK,uO=onday(K)+la[rows][:,None],onday(OLD)+la[rows][:,None]
np.savez_compressed("out/t29.npz",G=G,N=N,N0=N0,site=sid[G])
W0,W1=wk(N0),wk(N); lg=np.log; rl=r[rows][G]; mp=z["map"][rows][G]
rep={}
for nm_,fig,top in [("old figure, old range (Vermont's table)",uO[G]+N0,tops(old["central_vt"],lime[G],mi[G],W0)),("old figure, old range (Virginia's table)",uO[G]+N0,tops(old["lexington_va"],lime[G],mi[G],W0)),("new figure, old range (Vermont's)",uK[G]+N0,tops(old["central_vt"],lime[G],mi[G],W0)),("new figure, new range",uK[G]+N0,tops(base,kn[G],mi[G],W0)),("new figure and new sum, new range",uK[G]+N,tops(base,kn[G],mi[G],W1))]: rep[nm_]=(fig,fig+lg(top)>=lg(line[G])[:,None])
both=np.isfinite(uO[G]).all(1); print("known to the old model",both.sum())
for t_,s0 in (("all gauges both models know",both),("on the 14 maps",both&(mp!="")),("the three test maps",both&np.isin(mp,list(old))),("the East",both&(z["lon"][rows][G]>-95))):
    print("\n"+t_); print(f"  {'':46s}"+"".join(f"{a:>26s}" for a in("under 5 sq mi","5 to 15","over 15")))
    for nm_,(fig,hit) in rep.items():
        l=f"  {nm_:46s}"
        for a,b in((0,5),(5,15),(15,1e9)):
            s=s0&(mi[G]>=a)&(mi[G]<b); ok=dang[G]&np.isfinite(fig)&np.isfinite(rep["old figure, old range (Vermont's table)"][0]); h=[100*hit[q][ok[q]].mean() for q in np.flatnonzero(s) if ok[q].sum()>=3]; tot=sum(ok[q].sum() for q in np.flatnonzero(s)); l+=f"{(f'{np.mean(h):.0f} of 100 ({len(h)} g, {tot} d)' if h else '-'):>26s}"
        print(l)
