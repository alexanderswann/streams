"""PRISM's 1991-2020 monthly normals, rain and air, 4 km (public, keyless), as numpy grids -> raw/prism.npz (ppt mm, tmean C: 12 x rows x cols, and the grid's corner and step)"""
import net,os,time,zipfile,numpy as np,rasterio
os.makedirs("raw/prism",exist_ok=True); N="/Users/mac/Fishing/data/raw/_national/prism_tmean_4km/"; out={}
for v in ("ppt","tmean"):
    A=[]
    for m in range(1,13):
        n=f"prism_{v}_us_25m_2020{m:02d}_avg_30y.zip"; p=N+n
        if not os.path.exists(p):
            p="raw/prism/"+n
            if not os.path.exists(p): net.save(f"https://services.nacse.org/prism/data/get/normals/us/4km/{v}/{m:02d}",p,timeout=120); time.sleep(2)
        z=[x for x in zipfile.ZipFile(p).namelist() if x.endswith((".tif",".bil"))][0]
        with rasterio.open(f"zip://{p}!{z}") as f: a=f.read(1).astype("f4"); a[a<-900]=np.nan; T=f.transform; A.append(a)
    out[v]=np.array(A); print(v,out[v].shape,np.nanmean(out[v],(1,2)).round(1))
np.savez_compressed("raw/prism.npz",west=T.c,north=T.f,step=T.a,**out)
