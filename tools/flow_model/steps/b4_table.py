"""the learning table of the natural gauges: descriptions + usual monthly flow -> out/t.npz; ok: in, by the stricter word for natural; sure: vetted by us or USGS's reference gauges (only these are tested on)"""
from features import *
g=pd.read_csv("out/g.csv",dtype={"site":str}); s=streamcat("gauges"); q=s.reindex(g.comid); q.columns=[c[:-2] if c.endswith("ws") else c for c in q.columns]; q=q.loc[:,~q.columns.duplicated()]; X=table(g.km2,g.lat,g.lon,q,fitted=True); z=np.load("out/um.npz"); c=pd.read_csv("closed_rivers.csv",dtype={"site":str}); C=q.canaldens.values; crop=(q.pctcrop2019+q.pcthay2019).values; dry=(q.precip9120<650).values|(g.lon<-103).values; sure=(g.vet|(g.g2=="Ref")).values
nat=sure|((C<.01)&(q.pctimp2019.values<15)&~(dry&(crop>2))&(g.stor_days.fillna(0).values<5)); A=np.full(len(g),np.nan)
try: a=streamcat("area_gauges").wsareasqkm; A=a[~a.index.duplicated()].reindex(g.comid).values
except Exception as e: print("no areas yet",e)
off=abs(np.log(A/g.km2.values)); print("segment's own basin over 1.5 times off the gauge's:",int((off>np.log(1.5)).sum()),"of",int(np.isfinite(off).sum())); own=~(off>np.log(1.5)); st=lambda v,n:np.array([str(x) for x in v],f"U{n}")
# closed: by site, then its whole river by today's numbers (the draw's own river numbers were given out anew on Dec 30, 9:38 pm)
np.savez_compressed("out/t.npz",X=X.values.astype("f4"),names=st(X.columns,20),U=z["U"],km2=g.km2.values,lat=g.lat.values,lon=g.lon.values,river=g.river.values,site=st(g.site,15),name=st(g.name,50),years=g.years.values,sure=sure,nat=nat,own=own,vet=g.vet.values,closed=g.river.isin(set(g.river[g.site.isin(c.site)])).values,**{"d_"+m:g["d_"+m].values for m in MAPS}); print("natural",len(g),"stricter",int(nat.sum()),"sure",int(sure.sum()),"without descriptions",int(X.elev.isna().sum()))
for m in MAPS: d=g["d_"+m].values; print(m,{r:(int((nat&(d<=r)).sum()),int((sure&(d<=r)).sum())) for r in(0,60,100,200)})
