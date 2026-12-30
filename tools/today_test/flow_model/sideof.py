"""a map's side channels (05_score.py's side_of) and second outlets of lakes (side_lake) -> side_<map>.csv, for lexflow2.py: python sideof.py <map's output folder> <out.csv> (the project's python)"""
import glob,sys,pandas as pd,pyogrio
L=[]
for f in sorted(glob.glob(f"{sys.argv[1]}/*/streams_scored.gpkg")):
    L.append(pyogrio.read_dataframe(f,columns=[c for c in ("sid","name","side_of","side_lake") if c in pyogrio.read_info(f)["fields"]],read_geometry=False))
s=pd.concat(L); k=s.side_of.notna()|(s.side_lake.notna() if "side_lake" in s else False); s[k].to_csv(sys.argv[2],index=False); print(len(s),"reaches,",int(k.sum()),"side channels or second outlets")
