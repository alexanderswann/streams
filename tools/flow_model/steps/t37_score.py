"""what another late-summer low flow on the cards would do to the fish score: only the depth reads it (scoring.deep_cover: deep cool water stands in for shade, at the most 10.5 points). Miles whose low and whose score move, by size. The stored score is taken apart first and must come out again.
argv: map, output folder of its build, folder with the table whose lows are tried (train.py WITHOUT --cards; none: the parts alone)"""
import sys,os,json,io,gzip,base64; m,B,F=sys.argv[1:4]; sys.path[:0]=[f"{B}/../../scripts"]; sys.dont_write_bytecode=True; os.environ["AREA"]=m; import numpy as np,pandas as pd; os.chdir(f"{B}/../.."); import scoring
s=pd.read_csv(f"{B}/stream_reaches_ranked.csv",low_memory=False).drop_duplicates("sid").reset_index(drop=True); f=lambda c,d=np.nan:pd.to_numeric(s[c],errors="coerce").fillna(d).values.astype(float) if c in s else np.full(len(s),float(d)); low=f("low_cfs"); mi=f("len_m")/1609.344; sq=f("area_full_km2")*.386102
sh=np.clip((1-(1-f("shade_pct",20)/100)*(1-.8*np.clip(f("canopy_pct",0)/100,0,1)))/.45,0,1); no=np.clip((f("northness",0)+.15)/.30,0,1); seen=np.ones(len(s)); big=f("river_km2") if "river_km2" in s else f("area_full_km2")
try: seen=np.asarray(scoring.shade_counts(big),float)
except Exception as x: print("shade on big rivers not known:",x)
th=f("thermal"); th=np.where(th>1.5,th/100,th); cool=np.full(len(s),.7)
def therm(c,l): d=scoring.deep_cover(l,c); cov=np.fmax(sh,d); return np.where(seen>=1,.5*c+.35*cov+.15*no,(1-.5*seen)*c+seen*.35*cov+seen*.15*no)
lo_,hi_=np.zeros(len(s)),np.ones(len(s))      # the water's own part, from the stored thermal term (it rises with it)
for _ in range(40): c=(lo_+hi_)/2; up=therm(c,low)<th; lo_,hi_=np.where(up,c,lo_),np.where(up,hi_,c)
cool=(lo_+hi_)/2; ok=np.isfinite(th)&(abs(therm(cool,low)-th)<.006); F_=np.ones(len(s))
for c in ("burn_factor","trout_factor","heat_factor","channel_factor","warm_factor","none_factor","barrier_factor","acid_factor"): F_*=f(c,1)
W=f("water_term"); W=np.where(W>1.5,W/100,W); g=scoring.band(f("gradient_pct"),1,scoring.GRAD_TOP,10) if hasattr(scoring,"GRAD_TOP") else None; rem=np.clip((f("approach_med_min",0)+(scoring.RIDE_REMOTENESS-1)*f("bike_med_min",0))/120,0,1); sc=f("fish_score"); base=sc/np.maximum(100*W*F_,1e-9)-.30*th-.15*np.asarray(g,float)-.25*rem      # = .30 x size term where all is as said
print(m,len(s),"stretches | thermal term taken apart on",round(100*ok.mean(),1),"of 100 | what is left for the size term lies in 0 to .30 on",round(100*np.mean(((base>-.012)&(base<.312))[(W*F_>.05)]),1),"of 100"); k30=30*W*F_
if F!="none":
    d=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{F}/{m}_flow.csv.gz.b64").read())))).drop_duplicates("sid").set_index("sid").reindex(s.sid); sp=np.array(json.load(open(f"{F}/{m}_flow.json"))["shapes"],float); mine=np.where(d.l.notna(),np.exp((d.l.values+sp[d.s.fillna(0).astype(int).values][:,12:20].min(1))/100),np.nan); meas=s.low_from.fillna("").astype(str).ne("").values|s.flow_from.fillna("").astype(str).ne("").values if "low_from" in s else np.zeros(len(s),bool); new=np.where(meas|(d.x.fillna(1).values==1)|~np.isfinite(mine),low,mine)
    dS=np.where(ok,k30*(therm(cool,new)-therm(cool,low)),0.); q=np.isfinite(low)&np.isfinite(new); r=new/np.maximum(low,.01); print("miles",round(mi.sum()),"| low flow stands (measured, a dam, no figure):",round(mi[meas].sum()))
    for t,v in (("all",sq>=0),("under 5 sq mi",sq<5),("5 to 25",(sq>=5)&(sq<25)),("25 and more",sq>=25)):
        v=v&q; h=lambda c:f"{mi[v&c].sum():6.0f}"; print(f"  {t:14s} {mi[v].sum():7.0f} mi | low moves by 10 %{h(abs(r-1)>.1)}, by 25 %{h(abs(r-1)>.25)}, to half or double{h((r<.5)|(r>2))} | middle x{np.median(r[v]):.2f} | score moves by 1 point{h(abs(dS)>=1)}, by 5{h(abs(dS)>=5)}, by 10{h(abs(dS)>=10)}; up{h(dS>=1)}, down{h(dS<=-1)}")
    i=np.argsort(-abs(np.nan_to_num(dS)))[:8]; print(pd.DataFrame(dict(name=s.name.values[i] if "name" in s else "",sq=sq[i].round(1),low=low[i].round(2),new=np.round(new[i],2),score=sc[i],moves=np.round(dS[i],1))).to_string())
