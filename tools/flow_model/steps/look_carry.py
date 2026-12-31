import subprocess,io,gzip,base64,os,sys,numpy as np,pandas as pd; sys.path[:0]=["prod"]; import carry
J="/Users/mac/Fishing/local"; g=lambda *a:subprocess.run(["git","-C","/Users/mac/Fishing",*a],capture_output=True).stdout; rd=lambda b:pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(b))),dtype={"g":str}).drop_duplicates("sid").set_index("sid"); F="data/today/central_vt_flow.csv.gz.b64"
old=set(pd.read_csv(f"/Users/mac/Fishing/local/work.noindex/flow-model/raw/build4/central_vt/stream_reaches_ranked.csv",usecols=["sid"],low_memory=False).sid)
for c in g("log","--format=%h","claude/live-score-gaps-tiles","--",F).decode().split():
    d=rd(g("show",f"{c}:{F}")); n=len(old&set(d.index)); 
    if len(d)==len(old) and n==len(old): break
else: sys.exit("no table with the old numbers")
print("table of the old numbering:",c,len(d)); os.makedirs("out/chk",exist_ok=True)
for f in (F,F.replace("csv.gz.b64","json")): open("out/chk/"+os.path.basename(f),"wb").write(g("show",f"{c}:{f}"))
e,_,ok=carry.carry("central_vt","out/chk",f"/Users/mac/Fishing/local/work.noindex/flow-model/raw/build4/central_vt",f"{J}/test5-central_vt/output/central_vt","out/chk2"); e=e.set_index("sid"); p=rd(open("out/page_4ae/central_vt_flow.csv.gz.b64").read()).reindex(e.index)
for k in ("x","w","r","g","q","f","k"):
    a,b=e[k],p[k]; q=(a.astype("string").fillna("-")==b.astype("string").fillna("-")) if k in "wg" else (pd.to_numeric(a,errors="coerce").astype(float).fillna(-1)-pd.to_numeric(b,errors="coerce").astype(float).fillna(-1)).abs()<=(2 if k in "rqf" else 0); print(k,"the same on",round(100*float(q.mean()),2),"%; set in mine",int(a.notna().sum() if k in "wrgq" else (a>0).sum()),"theirs",int(b.notna().sum() if k in "wrgq" else (b>0).sum()))
print("late-summer drainage check: level within 10 %",round(100*float(((e.l.astype(float)-p.l).abs()<10).mean()),1),"%")
