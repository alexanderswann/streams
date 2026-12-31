"""what describes a creek, from its segment's StreamCat row, its place and size -> one table, the same at gauges and stretches"""
from common import *; import glob
_P=None
def prism(lat,lon):
    global _P
    if _P is None: _P=dict(np.load(W+"raw/prism.npz"))
    r=((_P["north"]-np.asarray(lat,float))/_P["step"]).astype(int); c=((np.asarray(lon,float)-_P["west"])/_P["step"]).astype(int); ok=(r>=0)&(r<621)&(c>=0)&(c<1405); r,c=np.clip(r,0,620),np.clip(c,0,1404); return [np.where(ok,_P[v][:,r,c],np.nan) for v in("ppt","tmean")]
_S={}
def streamcat(which="gauges"):
    if which not in _S: _S[which]=pd.concat([pd.read_pickle(f) for f in sorted(glob.glob(W+f"raw/sc/{which}_*.pkl"))]).drop_duplicates("comid").set_index("comid")
    return _S[which]
BASIN=["precip9120","tmean9120","tmin9120","tmax9120","precip_minus_evt","elev","wetindex","clay","sand","om","perm","rckdep","wtdep","hydrlcond","compstrgth","cao","sio2","al2o3","k2o"]
SURF=["carbresid","coastcrs","alluvcoast","colluvsed","eolfine","eolcrs","extruvol","glaclakecrs","glaclakefine","glactilclay","glactilcrs","glactilloam","hydric","noncarbresid","silicic"]
LAND=["pctow2019","pctice2019","pcthbwet2019","pctwdwet2019","pctcrop2019","pcthay2019","pctimp2019","pcturbop2019","pctgrs2019","pctshrb2019"]
FITTED=["bfi","runoff"]      # drawn from gauges themselves: only where told
def water_year(P,T):
    """a simple year of water, month by month, from the basin's rain (mm) and air (C): snow, melt, thirst of the air (Hamon's kind by Thornthwaite's heat), a soil of 150 mm, a slow store that gives a quarter a month -> what runs off each month (mm), 12 x n; and the snow on April 1st"""
    n=P.shape[1]; days=np.array([31,28,31,30,31,30,31,31,30,31,30,31.])[:,None]; I=np.clip(T/5,0,None)**1.514; I=I.sum(0).clip(1); a=6.75e-7*I**3-7.71e-5*I**2+1.792e-2*I+.49239; L=np.array([.80,.89,.99,1.10,1.20,1.25,1.23,1.14,1.03,.92,.82,.77])[:,None]; pet=16*L*(days/30)*np.clip(10*np.clip(T,0,None)/I,0,None)**a
    fs=np.clip((2.5-T)/5.5,0,1); snow=np.zeros(n); soil=np.full(n,75.); gw=np.full(n,50.); Q=np.zeros((12,n)); S4=np.zeros(n)
    for yr in range(6):
        for m in range(12):
            if m==3: S4=snow.copy()
            snow=snow+P[m]*fs[m]; melt=np.minimum(snow,np.clip(T[m]+1.5,0,None)*days[m]*2.6); snow=snow-melt; w=P[m]*(1-fs[m])+melt; q=.08*w; w=w-q; soil=soil+w; et=np.minimum(pet[m],soil*np.minimum(1,pet[m]*0+1)); et=pet[m]*np.clip(soil/150,0,1).clip(0,1); et=np.minimum(et,soil); soil=soil-et; ex=np.clip(soil-150,0,None); soil=soil-ex; gw=gw+ex; b=.3*gw; gw=gw-b; Q[m]=q+b
    return Q,S4
def table(km2,lat,lon,sc,fitted=False,place=True):
    """sc: a frame with the BASIN.. columns of the creek's own basin (ws or, for a creek inside one segment's land, cat), the same order as km2"""
    lat,lon=np.asarray(lat,float),np.asarray(lon,float); g=lambda c: pd.to_numeric(sc[c],errors="coerce").values.astype(float); x={"la":np.log(np.maximum(np.asarray(km2,float),.03))}
    if place: x.update(lat=lat,lon=lon)
    for c in BASIN: v=g(c); x[c]=np.log(np.maximum(v,.001)) if c in("precip9120","hydrlcond","perm","om") else v
    for c in SURF: x[c]=g("pct"+c)
    for c in LAND: x[c]=g(c)
    x["forest"]=g("pctconif2019")+g("pctdecid2019")+g("pctmxfst2019"); x["conif"]=g("pctconif2019")
    if fitted: x.update({c:g(c) for c in FITTED})
    P,T=prism(lat,lon); f=g("precip9120")/np.maximum(P.sum(0),1); dt=g("tmean9120")-T.mean(0); P=P*f; T=T+dt; P=np.where(np.isfinite(P),P,np.nanmean(P,1)[:,None]); T=np.where(np.isfinite(T),T,np.nanmean(T,1)[:,None]); Q,S=water_year(P,T)
    for m in range(12): x[f"wb{m+1}"]=np.log(np.maximum(Q[m],.05)); 
    for m in (1,4,7,8,9,10): x[f"p{m}"]=np.log(np.maximum(P[m-1],.5)); x[f"t{m}"]=T[m-1]
    x["wbyr"]=np.log(np.maximum(Q.sum(0),1)); x["swe4"]=S; x["psum"]=np.log(P[5:9].sum(0)/np.maximum(P.sum(0),1)+.01)
    d=pd.DataFrame(x).astype("f4"); return d
