"""USGS turns the page away: before (the page without the Corps) and with it, against the same moment with USGS answering. corpsback.py <site before> <site with> <map>
Counts the requests that went to the Corps through everything a visitor may do; all answers are stored ones."""
import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd, numpy as np
a_,b_,m=sys.argv[1:4]; mi=json.load(open(f"out/mi_{m}.json"))
s=open(f"root_{m}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; PR=json.dumps([{k:f["properties"].get(k) for k in ("n","a","q","dr","dq","fl")} for f in D["streams"]["features"]])
JS="()=>{const P="+PR+""";const C=troutToday.core,X=C.X,o=[];for(let i=0;i<X.n;i++){const R=C.rate(i);o.push(R?[R.src,R.unk||0,+R.rating.toFixed(2),+Math.log10(R.ratio||1).toFixed(3),(w=>w&&w[0]===1?w[1]:"")(P[i]?C.waterWarn(R,P[i]):0)]:null)}return {o,n:C.L.rows.length,more:(C.L.more||[]).length,flow:Object.entries(C.L.S.flow).map(([s,v])=>[s,v[0],v[4]||0]),kept:C.L.S.kept||0,corps:C.L.S.corps||0,err:C.L.S.err}}"""
cw=lambda: [u for u in quiet.given if "usace" in u]
R={}
def busy(g): g.route(lambda u:"usgs.gov" in u, lambda r:r.fulfill(status=429,headers=stored.HEAD,body='{"error":{"code":"OVER_RATE_LIMIT"}}'))
with page(b_,m,"as",today=True) as g: R["usgs"]=g.evaluate(JS); print("USGS answers: requests to the Corps",len(cw()))
with page(a_,m,"busy",today=True) as g: R["before"]=g.evaluate(JS); print("before: requests",len(cw()))
with page(b_,m,"busy",today=True) as g:
    R["corps"]=g.evaluate(JS); n1=len(cw()); print("USGS busy: requests to the Corps",n1,"|",(cw() or ["-"])[0][:150])
    print("key:",g.evaluate("()=>troutToday.core.key?troutToday.core.key():(document.querySelector('.td-kn')||{parentElement:{innerText:''}}).parentElement.innerText")[:900])
    for _ in range(4): g.evaluate("()=>troutToday.load?troutToday.load(true):troutToday.core.load&&troutToday.core.load(true)"); g.wait_for_timeout(300)
    print("after four taps on Update:",len(cw())); g.reload(wait_until="domcontentloaded"); g.wait_for_function("()=>window.troutToday&&troutToday.core.L&&(troutToday.core.L.byDrain||0)"); x=g.evaluate(JS); print("after a reload:",len(cw()),"requests; Corps readings still there:",sum(v[2] for v in x["flow"])); print("errors",[e for e in g.err if "429" not in e and "Failed to load" not in e][:4])
for st,nm in ((a_,"kept0"),(b_,"kept")):
  with page(st,m,"as",today=True) as g:
    n0=len(cw()); g.evaluate("()=>{for(const k of Object.keys(localStorage)){try{const o=JSON.parse(localStorage[k]);if(o&&o.flow&&o.day&&!o.next){o.t-=5*36e5;for(const s in o.flow)o.flow[s][1]-=5*36e5;localStorage[k]=JSON.stringify(o)}}catch(e){}}}"); busy(g); g.reload(wait_until="domcontentloaded"); g.wait_for_function("()=>window.troutToday&&troutToday.core.L&&(troutToday.core.L.byDrain||0)"); R[nm]=g.evaluate(JS); print(nm,"this morning's readings kept, USGS busy now: requests",len(cw())-n0,"| kept",R[nm]["kept"],"| from the Corps",sum(v[2] for v in R[nm]["flow"]),"of",len(R[nm]["flow"]))
json.dump(R,open(f"out/corpsback_{m}.json","w"))
mi=np.array(mi[:len(R["usgs"]["o"])]); T=[]
for k in ("usgs","before","corps","kept0","kept"):
    o=R[k]["o"]; f=lambda c:round(float(sum(w for w,r in zip(mi,o) if r and c(r))),1)
    d=[(w,abs(r[3]-u[3])) for w,r,u in zip(mi,o,R["usgs"]["o"]) if r and u and r[0] in("near","river","here") and u[0] in("near","river","here")]
    T.append(dict(case=k,gauges=R[k]["n"],own=f(lambda r:r[0] in("here","river")),near=f(lambda r:r[0]=="near"),usual=f(lambda r:r[0]=="usual" and not r[1]),not_known=f(lambda r:r[1]>0),warned=f(lambda r:bool(r[4])),dangerous=f(lambda r:"dangerous" in (r[4] or "")),off_med=round(float(np.average([x[1] for x in d],weights=[x[0] for x in d])),3) if d else None))
print(pd.DataFrame(T).to_string())
for a,b in (("before","corps"),("kept0","kept"),("usgs","corps")):
    L={}
    for w,x,y in zip(mi,R[a]["o"],R[b]["o"]):
        if not x or not y: continue
        p,q=x[4] or "",y[4] or ""; k="lost" if p and not q else "new" if q and not p else "milder" if "dangerous" in p and "dangerous" not in q else "stronger" if "dangerous" in q and "dangerous" not in p else None
        if k: L.setdefault(k,{}).setdefault((x[0]+str(x[1])+">"+y[0]+str(y[1]),p[:90],q[:90]),[0])[0]+=w
    print(a,"->",b,{k:round(sum(v[0] for v in d.values()),1) for k,d in L.items()})
    for k in ("lost","milder"):
        for z,v in sorted(L.get(k,{}).items(),key=lambda e:-e[1][0])[:5]: print("   ",k,round(v[0],1),z)
