"""shared by the flow model's scripts: where things lie, rivers, sizes, seasons, scores"""
import os, re, numpy as np, pandas as pd
W="/Users/mac/Fishing/local/work.noindex/flow-model/"; RAW="/Users/mac/Fishing/data/raw/"; FM="/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/"
MAPS=["central_vt","lexington_va","jackson"]; BUILT=dict(central_vt="test3-central_vt",jackson="test3-jackson",lexington_va="test4-lexington_va")
SIZES=[0,5,15,25,100,1e9]; SNAMES=["<5","5-15","15-25","25-100",">100"]; SEASON={**{m:"Jan-Mar" for m in(1,2,3)},**{m:"Apr-Jun" for m in(4,5,6)},**{m:"Jul-Oct" for m in(7,8,9,10)},**{m:"Nov-Dec" for m in(11,12)}}
size=lambda km2: np.asarray(pd.cut(np.asarray(km2,float)/2.589988,SIZES,labels=SNAMES).astype(str))
def miles(lat1,lon1,lat2,lon2):
    la1,lo1,la2,lo2=[np.radians(np.asarray(v,float)) for v in(lat1,lon1,lat2,lon2)]; h=np.sin((la2-la1)/2)**2+np.cos(la1)*np.cos(la2)*np.sin((lo2-lo1)/2)**2; return 3958.8*2*np.arcsin(np.sqrt(np.clip(h,0,1)))
W1=dict(CR="CREEK",CK="CREEK",CRK="CREEK",C="CREEK",R="RIVER",RI="RIVER",RIV="RIVER",RV="RIVER",BR="BRANCH",B="BRANCH",BRK="BROOK",BK="BROOK",FK="FORK",F="FORK",N="NORTH",NO="NORTH",S="SOUTH",SO="SOUTH",E="EAST",W="WEST",M="MIDDLE",MID="MIDDLE",TRIB="TRIBUTARY",TR="TRIBUTARY",UNN="UNNAMED",LTL="LITTLE",L="LITTLE",BG="BIG",MTN="MOUNTAIN",MT="MOUNT")
W2=dict(NF="NORTH FORK",SF="SOUTH FORK",MF="MIDDLE FORK",EF="EAST FORK",WF="WEST FORK",NB="NORTH BRANCH",SB="SOUTH BRANCH",EB="EAST BRANCH",WB="WEST BRANCH",MB="MIDDLE BRANCH")
def core(s):
    s=re.sub(r"[^A-Z0-9@ ]"," ",str(s).upper()); s=re.split(r"\b(?:AT|NEAR|NR|ABOVE|ABV|AB|BELOW|BLW|BEL|BL|IN|ON|DOWNSTREAM|DS|DSTREAM|UPSTREAM|US|USTREAM|MOUTH|AND|SITE|STATION|HWY|RT|ROUTE|RD|MI|MILES|SEC)\b|@",s)[0]; return re.sub(r"\s+"," "," ".join(W2.get(t,W1.get(t,t)) for t in s.split())).strip()
class Union:
    def __init__(s,n): s.p=list(range(n))
    def f(s,i):
        while s.p[i]!=i: s.p[i]=s.p[s.p[i]]; i=s.p[i]
        return i
    def u(s,i,j): s.p[s.f(i)]=s.f(j)
def rivers(names,lat,lon,*keys,within=40):
    """a number a place: one river's name within 40 miles, or one key (a river line, a site number, a segment) in common"""
    n=len(names); c=np.array([core(x) for x in names]); lat,lon=np.asarray(lat,float),np.asarray(lon,float); U=Union(n)
    for k in keys:
        k=pd.Series(np.asarray(k,object)); k=k[k.notna()&(k.astype(str)!="")]
        for _,v in k.groupby(k): i=v.index.values; [U.u(j,i[0]) for j in i[1:]]
    for w,v in pd.Series(np.arange(n)).groupby(c):
        if len(w)<=2 or len(v)<2 or w.startswith("UNNAMED") or w=="TRIBUTARY": continue
        i=v.values
        for a in range(1,len(i)):
            d=miles(lat[i[a]],lon[i[a]],lat[i[:a]],lon[i[:a]]); [U.u(i[a],j) for j in i[:a][d<within]]
    return np.array([U.f(i) for i in range(n)])
def parts(g,k=10,seed=3): r=np.random.default_rng(seed).permutation(np.unique(g)); return pd.Series(g).map({x:i%k for i,x in enumerate(r)}).values
def bounds():
    import geopandas as gpd; f=W+"raw/boxes.csv"
    if not os.path.exists(f):
        o=[]
        for m in sorted(os.listdir(RAW)):
            p=f"{RAW}{m}/_shared/flow/gauge_sites.gpkg"; v=f"{RAW}{m}/_shared/flow/nhdplus_v2.gpkg"
            if os.path.exists(v) and not m.startswith("_"): import pyogrio; from pyproj import Transformer; I=pyogrio.read_info(v); b=I["total_bounds"]; o.append((m,*Transformer.from_crs(I["crs"],4326,always_xy=True).transform_bounds(*b)))
        pd.DataFrame(o,columns=["map","w","s","e","n"]).to_csv(f,index=False)
    return pd.read_csv(f).set_index("map")
def to_box(lat,lon,b): return miles(lat,lon,np.clip(lat,b.s,b.n),np.clip(lon,b.w,b.e))
