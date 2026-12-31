"""the wading tops onto a finished table, by train.py's own function, without filling it again. argv: map, output folder of the build, folder of the table before"""
import sys; sys.path[:0]=["prod"]; import io,gzip,base64,json,pandas as pd,train
m,B,old=sys.argv[1:4]; f=f"out/page/{m}_flow"; d=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f+".csv.gz.b64").read()))),dtype={"g":str}); j=json.load(open(f+".json")); j["wade"],c=train.wade(old,m,d,B,json.load(open("prod/range.json"))); d=d.drop(columns=[k for k in ("c","keep","keepq") if k in d])
for k in ("q","m"): d[k]=d[k].astype("Int64")
d.insert(list(d.columns).index("v")+1,"c",c); b=base64.b64encode(gzip.compress(d.to_csv(index=False).encode(),9,mtime=1)).decode(); open(f+".csv.gz.b64","w").write("\n".join(b[i:i+100] for i in range(0,len(b),100))+"\n"); json.dump(j,open(f+".json","w"),separators=(",",":")); print(m,"limestone class on",int(c.sum()),"of",len(d),"| tops",j["wade"]["top"][0][0])
