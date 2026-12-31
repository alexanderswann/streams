"""a filled page table against the low flow the cards show: where the card's low was measured (gauge, hand, short, state) it must agree within 1.15; and how far the rest lies from it. argv: map, built folder, table folder"""
import sys,io,gzip,base64,json,numpy as np,pandas as pd; m,B,F=sys.argv[1:4]
rd=lambda f:pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f).read()))),dtype={"g":str}).drop_duplicates("sid").set_index("sid"); d=rd(f"{F}/{m}_flow.csv.gz.b64"); C=np.array(json.load(open(f"{F}/{m}_flow.json"))["shapes"],float)/100
s=pd.read_csv(f"{B}/stream_reaches_ranked.csv",usecols=["sid","name","low_cfs","low_from","low_note","flow_from","area_full_km2"],low_memory=False).drop_duplicates("sid").set_index("sid").reindex(d.index); q=np.exp(d.l.values/100+C[d.s.values][:,12:20].min(1)); c=s.low_cfs.values.astype(float); ok=np.isfinite(c)&(c>=.03)&(d.x.values==0); r=q/np.where(ok,c,np.nan)
print("low_from",s.low_from.fillna("-").value_counts().head(8).to_dict(),"| flow_from",s.flow_from.fillna("-").value_counts().head(8).to_dict()); me=ok&(s.low_from.notna()|s.flow_from.notna()).values
t=lambda v:f"{v.sum()} stretches, mine/card's middle x{np.median(r[v]):.2f} [10-90 % {np.percentile(r[v],10):.2f} {np.percentile(r[v],90):.2f}], within 1.15: {100*np.mean(abs(np.log(r[v]))<=np.log(1.15)):.0f} %, within 1.5: {100*np.mean(abs(np.log(r[v]))<=np.log(1.5)):.0f} %"
mi=s.area_full_km2.values/2.59; print("measured or gauged low:",t(me)); 
for k in s.low_from[me].dropna().unique(): print("   low_from",k,":",t(me&(s.low_from==k).values))
for k in s.flow_from[me].dropna().unique(): print("   flow_from",k,":",t(me&(s.flow_from==k).values))
for a,b in ((0,2),(2,10),(10,50),(50,1e9)): v=ok&~me&(mi>=a)&(mi<b); print(f"not measured {a}-{b:.0f} sq mi:",t(v)) if v.any() else None
