"""the warnings to keep on two stretches (column keep, a bit a half-month) put into a flow table: keepfix.py <folder>"""
import sys, io, gzip, base64, pandas as pd
p=sys.argv[1]+"/lexington_va_flow.csv.gz.b64"; t=gzip.decompress(base64.b64decode(open(p).read())).decode(); L=t.split("\n"); c=L[0].split(",").index("keep"); K={"roanoke_smith_mtn:s1522":(1<<9)|(1<<23),"roanoke_smith_mtn:s4399":1<<10}; n=0
for j,l in enumerate(L):
    s=l.split(",",1)[0]
    if s in K: f=l.split(","); a=int(float(f[c] or 0)); f[c]=str(a|K[s]); L[j]=",".join(f); n+=1; print(s,"keep",a,"->",f[c])
assert n==2; e=base64.b64encode(gzip.compress("\n".join(L).encode(),9,mtime=1)).decode(); open(p,"w").write("\n".join(e[i:i+100] for i in range(0,len(e),100))+"\n")
