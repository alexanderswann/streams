"""Jackson's day test again (OLD-USUAL-TEST-dec30.md: 73 of 100 at the gauges, 42 at the places under 25 sq mi) for what ships: the old usual flow of a hidden river as it was, set on the card's low with the same river hidden (w33g: the cards' step at places it doesn't know) the same cfs off or on all year (A), and by the season (C). The page's news. July-October days within 50 %, a place counts once. Open places only"""
import sys,numpy as np,pandas as pd; sys.path[:0]=["prod6","prod","code"]; import closed,season,json,gzip,base64,io,stretches as S
O=np.load("out/v6/places.npz"); p6=np.load("out/v6/p.npz"); d=pd.read_pickle("out/t33.pkl"); d=d[d["map"]=="jackson"]; P=np.load("out/p.npz"); key={(str(a),str(m),bool(g)):i for i,(a,m,g) in enumerate(zip(P["site"],P["map"],P["gauge"]))}; W=np.load("out/w33g_jackson.npz"); card=dict(zip(W["i"].tolist(),W["card"].tolist())); t=pd.read_pickle("out/t31.pkl"); t=t[(t["map"]=="jackson")&(t.season=="Jul-Oct")]
d=d[d.mo.isin([7,8,9,10])]; places=np.array(sorted(d.i.unique())); closed.guard("the day test's places",[str(O["site"][i]) for i in places]); s=S.table("out/six/sixth/jackson/built"); ls=season.loses(s); at=S.standing(s,np.array(list(s.line),object),O["lat"][places],O["lon"][places],O["km2"][places].astype(float),[""]*len(places)); pos=pd.Series(np.arange(len(s)),index=s.sid)
day=lambda K,hx:K[np.floor(hx).astype(int)%24]*(1-hx%1)+K[(np.floor(hx).astype(int)+1)%24]*(hx%1)
H=np.load('out/oldp_rows.npz')['K']; rows=[]      # (hand-measured places: the old model's answers with the river hidden, h1.load(['old']) by the rows of p.npz)
for i,x in zip(places,at):
    q=d[d.i==i].iloc[0]; was=t[t.i==i].w50_0; g=bool(O["gauge"][i]); K=p6["old11"][i]+np.log(O["km2"][i]); k=key.get((str(O["site"][i]),str(O["map"][i]) if (str(O["site"][i]),str(O["map"][i]),g) in key else "",g)); K=K if g else H[k]+np.log(O['km2'][i]); c=card.get(k); lose=bool(x) and bool(ls[pos[x]]); A=K.copy()
    if c is not None:
        c=c+np.log(O["km2"][i]); l0=K[12:20].min()
        if abs(c-l0)>np.log(1.15): A=np.log(np.maximum(np.exp(K)+np.exp(c)-np.exp(l0),np.exp(c)))
    C=A.copy(); C[season.TAKEN]=np.log(np.maximum(np.exp(K[season.TAKEN])+min(np.exp(c)-np.exp(K[season.TAKEN]).min(),0),np.exp(c))) if lose and c is not None else A[season.TAKEN]; cold=np.setdiff1d(np.arange(24),season.TAKEN); C[cold]=np.maximum(A,K)[cold] if lose else A[cold]; rows.append(dict(i=i,src=q.src,name=str(O["name"][i])[:34],mi=q.mi,lose=lose,has=c is not None,K=K,A=A,C=C,w50_0=was.iloc[0] if len(was) else np.nan))
r=pd.DataFrame(rows); out=[]
hx=lambda m,dd:(m-1)*2+(dd-8)/15
d=d.reset_index(drop=True)
# t33 keeps the month but not the day: the usual flow of the day is un there, so the change of the usual is read at the same place of the year by un itself (K is its curve)
for _,q in r.iterrows():
    v=d[(d.i==q.i)&d.mo.isin([7,8,9,10])]; 
    if not len(v): continue
    g=np.linspace(12-.5,20.5,400); kk=day(q.K,g); mo=(np.floor((g+.5)/2).astype(int)%12)+1; j=np.array([(lambda w:w[np.argmin(np.abs(kk[w]-u))])(np.flatnonzero(mo==m)) if (mo==m).any() else np.argmin(np.abs(kk-u)) for u,m in zip(v.un.values,v.mo.values)]); gap=np.abs(kk[j]-v.un.values).max(); w=lambda X:(lambda a,b:np.mean((np.abs(a/b-1)<=.5)|((a<.1)&(b<.1)))*100)(np.exp(v.f0.values+day(X,g)[j]-kk[j]),np.exp(v.o.values)); out.append(dict(name=q["name"],src=q.src,mi=q.mi,lose=q.lose,has=q.has,gap=gap,was=q.w50_0,page=w(q.K),A=w(q.A),C=w(q.C)))
o=pd.DataFrame(out); print(o.round(1).to_string()); print("biggest gap of the day's place",o.gap.max().round(3))
for n,k in [x for x in (("gauges",o.src=="gauge"),("under 25 sq mi",o.mi<25),("all",o.mi>0),("on creeks that lose water",o.lose)) if x[1].any()]: print(n,int(k.sum()),"places, with a hidden card low",int(o.has[k].sum()),"| within 50 %: on Dec 30",o.was[k].mean().round(),"| page",round(o.page[k].mean()),"A",round(o.A[k].mean()),"C",round(o.C[k].mean()))
