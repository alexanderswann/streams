"""Jackson in the sixth version: the page's own table and nothing new, only on the new build's stretches (carry.py did that) and on the late-summer flow the new cards show (one low flow on a card): where it is over 15 % apart (the page's own step's bound) the same cfs is added or taken all year, never under that low. Not where a gauge of three years stands, not under springs measured three times (f). Level and shape stay in the table's own words (its shapes). Its range, its test, its news: as the page had them. The exact curves go to <keep>/filled_<map>.npz, for words.py.
Where a creek loses its water on the way down, the season rule of season.py holds.
argv: map, the build's output folder, folder with the carried table (changed in place), keep, the build's data/raw/<map>/_shared/flow (the measurements)"""
import sys,json,gzip,base64,io; sys.path[:0]=["code","prod6"]; import numpy as np,pandas as pd,stretches as S,train
m,B,O,KEEP=sys.argv[1:5]; argv_raw=sys.argv[5] if len(sys.argv)>5 else ""; p=f"{O}/{m}_flow.csv.gz.b64"; d=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(p).read()))),dtype={"g":str}); j=json.load(open(f"{O}/{m}_flow.json")); C=np.array(j["shapes"],float)/100
for k in ("q","m"): d[k]=d[k].astype("Int64")
s=S.table(B); assert set(d.sid)<=set(s.sid),"another build's numbers"
n0=len(d); d=d.drop_duplicates("sid").set_index("sid").reindex(s.sid).reset_index(); miss=d.l.isna().values.copy(); km=s.km2.values; dn=s.down.values      # a stretch the old build hadn't: the usual flow a square mile of the one it runs into or that runs into it (the nearest in size), else of the nearest one of its size; how sure: the least
up=[[] for _ in dn]; [up[k].append(i) for i,k in enumerate(dn) if k>=0]; mid=np.array([g.interpolate(.5,normalized=True).coords[0] for g in s.line]); todo=list(np.flatnonzero(miss)); from_=np.full(len(d),-1)
while todo:
    left=[]; got=[]
    for i in todo:
        c=[k for k in [dn[i],*up[i]] if k>=0 and not miss[k] and abs(np.log(km[k]/km[i]))<np.log(3)]
        if c: got.append((i,min(c,key=lambda k:abs(np.log(km[k]/km[i])))))
        else: left.append(i)
    if not got:
        ok=np.flatnonzero(~miss)
        for i in left: got.append((i,ok[np.argmin(np.hypot(*(mid[ok]-mid[i]).T)*69+5*abs(np.log(km[ok]/km[i])))]))
        left=[]
    for i,k in got: d.loc[i,["s","x","w"]]=d.loc[k,["s","x","w"]].values; d.loc[i,"l"]=round(d.l[k]+100*np.log(km[i]/km[k])); d.loc[i,["f","keep","keepq"]]=0; d.loc[i,"k"]=d.k.max(); miss[i]=False
    todo=left
for k in ("l","s","k","x","f","keep","keepq"): d[k]=d[k].astype(int)
print(f"{len(d)-n0} stretches the build before hadn't: by the stretch they join")
F=pd.read_csv("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/F.csv",dtype={"site_no":str},low_memory=False); F=F[(F["map"]==m)&(F.yrs>=3)]; at=S.standing(s,np.array(list(s.line),object),F.lat.values,F.lon.values,F.km2.values,F.sid.astype(str).values); fixed=d.sid.isin(set(at)-{""}).values|(d.f.fillna(0)>0).values
has=d.l.notna().values; Q=np.where(has[:,None],d.l.fillna(0).values[:,None]/100+C[d.s.fillna(0).astype(int)],np.nan); old=Q.copy(); low=s.low_cfs.values.astype(float); Q2=np.where(has[:,None],Q,0.); train.on_cards(Q2,np.where(has&(abs(np.log(np.maximum(low,.003))-Q2[:,12:20].min(1))>np.log(1.15)),low,np.nan),fixed); Q=np.where(has[:,None],Q2,np.nan); ch=np.flatnonzero(has&(abs(Q-old)>1e-9).any(1)); l=Q[ch].mean(1); sh=np.zeros(len(ch),int)
import os,season
low_=season.loses(s) if os.environ.get("SEASON")!="off" else np.zeros(len(d),bool); own=np.zeros(0,int)      # the rule of the season (season.py; the overview, Dec 31, 2 pm): SEASON=off is the table with the same cfs off all year
if low_.any(): Q,own=season.keep(s,Q,old,low_&has&~fixed,argv_raw)
for a in range(0,len(ch),2000): b=slice(a,a+2000); sh[b]=np.abs((Q[ch[b]]-l[b,None])[:,None]-(C-C.mean(1)[:,None])[None]).mean(2).argmin(1)
l=Q[ch][:,12:20].min(1)-C[sh][:,12:20].min(1); d.loc[ch,"l"]=np.round(100*l).astype(int); d.loc[ch,"s"]=sh; 
if len(own):      # their yearly curves can't be said with the table's own: each has its own. The page has one character for a curve, 90 in all, but packs none on a map that shows no flow in cfs (todaylive.flows): only there
    assert not j.get("test"),"a map with figures in cfs can't have over 90 curves"
    c_=np.round(100*Q[own]).astype(int); m_=np.round(c_.mean(1)).astype(int); u_,at_=np.unique(c_-m_[:,None],axis=0,return_inverse=True); d.loc[own,"l"]=m_; d.loc[own,"s"]=len(C)+at_.ravel(); j["shapes"]=j["shapes"]+u_.tolist(); json.dump(j,open(f"{O}/{m}_flow.json","w"),separators=(",",":")); print(f"{m}: {len(u_)} curves of their own beside the {len(C)}")
e=base64.b64encode(gzip.compress(d.to_csv(index=False).encode(),9,mtime=1)).decode(); open(p,"w").write("\n".join(e[i:i+100] for i in range(0,len(e),100))+"\n")
mi=s.len_m.values/1609; far=abs(Q[:,12:20].min(1)-old[:,12:20].min(1))>np.log(1.1); print(f"{m}: the page's own table; put on the card's low flow: {len(ch):,} stretches ({mi[ch].sum():.0f} miles), by over 10 %: {mi[np.nan_to_num(far).astype(bool)].sum():.0f} miles; {int(has.sum()):,} of {len(d):,} stretches have a usual flow")
np.savez_compressed(f"{KEEP}/filled_{m}.npz",sid=np.array([str(x) for x in d.sid]),Q=Q.astype("f4"),fixed=fixed,km2=s.km2.values)
