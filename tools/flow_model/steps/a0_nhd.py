import net, os, subprocess
B="https://dmap-data-commons-ow.s3.amazonaws.com/NHDPlusV21/Data/NationalData/"; os.makedirs("raw/nhd",exist_ok=True)
for f in ("GageInfo_05","GageLoc_05","Gage_Smooth_01","Catchment_WBDHUC12_Crosswalk_01"):
    p=net.save(B+f"NHDPlusV21_NationalData_{f}.7z",f"raw/nhd/{f}.7z",timeout=600); os.makedirs(f"raw/nhd/{f}",exist_ok=True); subprocess.run(["tar","-xf",p,"-C",f"raw/nhd/{f}"],check=True); print(f,os.path.getsize(p))
