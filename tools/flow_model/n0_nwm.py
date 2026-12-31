"""NOAA's National Water Model, 44 years by the hour (no gauge read into it): the daily mean at our gauges' segments -> raw/nwm/<time chunk>_<segment chunk>.npy. A benchmark, and perhaps a witness of the day's rain. argv: plan | get <first year> <last year>"""
import sys; sys.path.insert(0,"code"); A=sys.argv[1:]; sys.argv=["x"]; from common import *; import zstandard, datetime as dt, time, glob; from net import get
B="https://noaa-nwm-retrospective-3-0-pds.s3.amazonaws.com/CONUS/zarr/chrtout.zarr/"; un=lambda b:zstandard.ZstdDecompressor().decompressobj().decompress(b); T0=dt.datetime(1979,2,1,1)
def ids():
    f="raw/nwm/ids.npy"
    if not os.path.exists(f): np.save(f,np.frombuffer(un(get(B+"feature_id/0").content),"<i8"))
    return np.load(f)
def wanted(reach=60):
    z=dict(np.load("out/p.npz")); s=pd.read_csv("out/g.csv",dtype={"site":str}).drop_duplicates("site").set_index("site"); com=s.comid.reindex(z["site"]).values.astype(float); F=pd.read_csv(FM+"hand.csv",dtype={"site":str},low_memory=False).drop_duplicates("site").set_index("site"); h=~z["gauge"]; com[h]=F.comid.reindex(z["site"][h]).values
    for m in MAPS: b,t=np.load(f"out/b_{m}.npz"),np.load(f"out/s_{m}.npz"); v=t["how"][b["stretch"]]==0; com[b["rows"][v]]=t["comid"][b["stretch"][v]]
    d=np.min([z["d_"+m] for m in MAPS],0); return z,com,d
if __name__=="__main__":
    I=ids(); z,com,d=wanted(); live=z["gauge"]&np.isfinite(z["low"]); print(len(I),"segments; ascending",bool((np.diff(I)>0).all()))
    for reach in (0,60,100):
        v=live&(d<=reach)&np.isin(com,I); p=np.searchsorted(I,com[v]) if (np.diff(I)>0).all() else np.array([np.flatnonzero(I==c)[0] for c in com[v]]); c=np.unique(p//30000); print("within",reach,"mi:",v.sum(),"gauges in",len(c),"chunks",c.tolist(),"| most in",np.bincount(p//30000)[c].tolist())
    if A and A[0]=="get":
        v=live&(d<=0)&np.isin(com,I); 
        if len(A)>3: keep=set(int(x) for x in A[3].split(","))
        p=np.searchsorted(I,com[v]); cs=np.unique(p//30000); cs=[c for c in cs if len(A)<4 or c in keep]; a=int((dt.datetime(int(A[1]),1,1)-T0).total_seconds()//3600//672); b=min(573,int((dt.datetime(int(A[2])+1,1,1)-T0).total_seconds()//3600//672)); n=0; t0=time.time(); by=0
        for t in range(b,a-1,-1):
            for c in cs:
                f=f"raw/nwm/{t}_{c}.npz"
                if os.path.exists(f): continue
                q=np.unique(p[p//30000==c]); r=get(B+f"streamflow/{t}.{c}").content; by+=len(r); Q=np.frombuffer(un(r),"<i4").reshape(672,-1)[:,q-c*30000].astype("f4"); Q[Q<0]=np.nan; hh=t*672+np.arange(672)+(T0.hour if True else 0)-6; day=(hh//24); u=np.unique(day); D=np.array([np.nansum(Q[day==x],0)*.01 for x in u],"f4"); N=np.array([(day==x).sum() for x in u]); np.savez(f,seg=I[q],day=u,s=D,n=N); n+=1
                if n%50==0: print(t,n,"pieces",round(by/1e6),"MB",round(time.time()-t0),"s",flush=True)
        print("done",n,round(by/1e6),"MB",round(time.time()-t0),"s")
