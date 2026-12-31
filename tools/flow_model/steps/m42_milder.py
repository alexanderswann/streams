"""wading words by stretch, old table against new, when the neighbours stand at 2 to 8 times the usual in each half-month (the page's sum: usual x ratio x top, high water): miles x cases that go from dangerous to less, by size. argv: map, folder of the build, folder old, folder new, [plain: without the wading tops]"""
import sys,io,gzip,base64,json,numpy as np,pandas as pd
m,B,A0,A1=sys.argv[1:5]; plain=len(sys.argv)>5; r=lambda f:pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{f}/{m}_flow.csv.gz.b64").read()))),dtype={"g":str}).set_index("sid"); a,b=r(A0),r(A1); b=b.reindex(a.index); ja,jb=(json.load(open(f"{f}/{m}_flow.json")) for f in (A0,A1)); q=pd.read_csv(f"{B}/stream_reaches_ranked.csv",usecols=["sid","len_m","area_full_km2"],low_memory=False).drop_duplicates("sid").set_index("sid").reindex(a.index); mi=q.len_m.values/1609; sq=q.area_full_km2.values/2.59; line=30*np.maximum(sq,.01)**.37; H=np.arange(24); se=((H>=12)&(H<20)).astype(int)
def top(j,k,key="range"): s=np.searchsorted(j["sq_mi"],sq,"right"); return np.array(j["range"])[k][np.arange(len(k)),s][:,se,2,1]
U=lambda d,j:np.exp((d.l.values[:,None]+np.array(j["shapes"],float)[d.s.values])/100); ta=top(ja,a.k.values); tb=top(jb,b.k.values)
if not plain: w=jb["wade"]; tb=np.maximum(tb,np.array(w["top"])[b.c.values,np.searchsorted(w["sq_mi"],sq,"right")][:,se,2])
ok=((a.x==0)&(b.x==0)).values; ua,ub=U(a,ja),U(b,jb); print(m,"without the wading tops" if plain else "with them")
for n,(lo,hi) in {"under 5":(0,5),"5 to 15":(5,15),"over 15":(15,1e9)}.items():
    s=ok&(sq>=lo)&(sq<hi); M=S=D=0
    for x in (2,3,4,6,8): da,db=ua[s]*x*ta[s]>=line[s][:,None],ub[s]*x*tb[s]>=line[s][:,None]; w_=mi[s][:,None]; D+=(w_*da).sum(); M+=(w_*(da&~db)).sum(); S+=(w_*(db&~da)).sum()
    print(f"  {n:8s} dangerous before {D:8.0f} mile-cases; milder {M:6.0f} ({100*M/D:.1f} %), stronger {S:6.0f} ({100*S/D:.1f} %)")
