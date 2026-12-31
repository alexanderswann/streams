"""The page's own sum for the days ahead (map_today.js rate) under every source of weather: run.py <map> [n days, all] -> out_<map>.json.gz. Site: the test site as it is online (5b), served from the finished folder; nothing goes out."""
import sys,os,json,gzip,time,subprocess,datetime as dt,numpy as np,pandas as pd
from playwright.sync_api import sync_playwright
W="/Users/mac/Fishing/local/work.noindex/live-score"; sys.path.insert(0,W+"/wt11/tools/test_site"); import stored
m=sys.argv[1]; lim=int(sys.argv[2]) if len(sys.argv)>2 else 0; H=W+"/wx/"; o=json.load(open(H+f"days_{m}.json")); t=o["t"]; ix={d:i for i,d in enumerate(t)}
from flows import flows,CLOSED
q=flows(m,"2026-04-01"); F={d:dict(zip(g.site_no,g.cfs)) for d,g in q.groupby("date")}
T={}
f=H+f"tt_{m}.json" if os.path.exists(H+f"tt_{m}.json") else f"{W}/today2/tt_{m}.json"
if os.path.exists(f):
    for s,v in json.load(open(f))["T"].items():
        if s in CLOSED: continue
        for d,x in v.items():
            if d>="2026-04-01": T.setdefault(d,{})[s]=x*9/5+32
N=lambda a:[None if v is None or v!=v else v for v in a]
plus=lambda d,k:(dt.date.fromisoformat(d)+dt.timedelta(k)).isoformat()
A=o["arch"]; npt=len(A["a"])
def flow(d): return {s:[float(v),0,0,(lambda y: None if y is None or y!=y else float(y))(F.get(plus(d,-1),{}).get(s))] for s,v in F.get(d,{}).items() if v==v}
def wx(d,src):                      # ten days before from the archive, today and three on from the source
    i=ix[d]; P=[]
    for j in range(npt):
        e={k:N(A[k][j][i-10:i+4]) for k in ("a","ax","r","sn","sun","cl","pr")}; e["pp"]=None
        if src not in ("arch","real"):
            for k in ("a","ax","r","sn"): e[k]=e[k][:10]+[None if v[j]!=v[j] else v[j] for v in o["src"][src][d][k]]
        if src=="real": e["r"]=e["r"][:10]+N([o["real"][j][x] for x in range(i,i+4)])
        P.append(e)
    return dict(t=t[i-10:i+4],p=P)
days=[d for d in o["days"] if plus(d,3) in F and ix[d]>=10]; days=days[::max(1,len(days)//lim)][:lim] if lim else days; SR=["now","nbm","ecmwf","gfs","avg3","real","arch"]
truth=sorted({plus(d,k) for d in days for k in (0,1,2,3)})
JS1="""()=>{const C=troutToday.core,X=C.X,by=new Map();for(const [i,s] of X.own){const g=X.g[X.gi.get(s)];if(!g||g.reg||(X.f[i]%8)&4)continue;const e=Math.abs(X.la[i]*.08-2-g.a),b=by.get(s);if(!b||e<b[1])by.set(s,[i,e])}
const th=[];for(const w of X.w){if(w.reg)continue;let b=null;for(const [i,s] of X.own)if(s===w.s&&!((X.f[i]%8)&4)){b=i;break}if(b!=null)th.push([w.s,b])}
return {g:[...by].map(([s,[i,e]])=>[s,i,e,X.g[X.gi.get(s)].a,X.cell[i]]),th,wx:X.D.wx.map(p=>[p[0],p[1]]),n:X.g.length,reg:X.g.filter(g=>g.reg).length,nw:X.w.length,warn:C.L&&C.L.S.day}}"""
JS2="""([S,wxs,g,th,ks])=>{const C=troutToday.core,out=[];for(const w of wxs){C.digest(Object.assign({now:{},err:[],t:0},S,{wx:w}));out.push(ks.map(k=>[g.map(i=>{const R=C.rate(i,k);if(!R||R.src!=='here')return null;return [R.r,R.z,R.rise,R.pc,R.hw,R.T*9/5+32,R.rating].map(v=>v==null?null:+v.toFixed(4)).concat(R.tsrc,(t=>!t?0:/dangerous/.test(t)?2:1)((C.waterWarn(R,{},false)||[0,''])[1]))}),th.map(i=>{const R=C.rate(i,k);return R?[+(R.T*9/5+32).toFixed(3),R.tsrc]:null}),g.map(i=>{const x=C.rate(i,k);return x&&x.w?+(x.w.r[x.j]||0).toFixed(3):null})]))}return out}"""
port=18771; srv=subprocess.Popen([sys.executable,f"{W}/wt11/scripts/serve.py",str(port),"--bind","127.0.0.1","--directory","/Users/mac/Fishing/local/fishing-test-site/site/docs"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    time.sleep(1.5)
    with sync_playwright() as p:
        b=p.chromium.launch(channel="chromium",headless=True,args=["--use-angle=metal","--ignore-gpu-blocklist",stored.ARG]); g=b.new_page(viewport={"width":900,"height":700})
        for h in ("api.waterdata.usgs.gov","waterservices.usgs.gov","api.open-meteo.com","archive-api.open-meteo.com","cwms-data.usace.army.mil"): g.route(f"**/{h}/**",lambda r:r.abort())
        g.goto(f"http://127.0.0.1:{port}/{m}/stream_map.html#mode=fish&when=today",wait_until="domcontentloaded"); g.wait_for_function("()=>window.troutToday&&troutToday.core.L&&troutToday.core.X&&troutToday.core.X.own",timeout=90000)
        ST=json.load(open(H+'step.json'))[m] if os.environ.get('OWNSTEP') else None
        if ST: g.evaluate('b=>{troutToday.core.X.P.step=b}',ST)
        M=g.evaluate(JS1); P=json.load(open(H+"pts.json"))["test5-"+m]; assert [[round(a,2),round(c,2)] for a,c in M["wx"]]==[[round(x[0],2),round(x[1],2)] for x in P],"other weather points"
        for a in ("g","th"): M[a]=[x for x in M[a] if x[0] not in CLOSED]
        G=[x[1] for x in M["g"]]; TH=[x[1] for x in M["th"]]; print(m,len(days),"days",days[0],days[-1],"| gauges",len(G),"of",M["n"],"(below dams",M["reg"],") thermometers",len(TH),"of",M["nw"],flush=True)
        a=time.time(); pred={}; tr={}
        for d in days: pred[d]=dict(zip(SR,g.evaluate(JS2,[dict(day=d,flow=flow(d),temp=T.get(plus(d,-1),{})),[wx(d,s) for s in SR],G,TH,[0,1,2,3]])))
        for d in truth: tr[d]=g.evaluate(JS2,[dict(day=d,flow=flow(d),temp=T.get(plus(d,-1),{})),[wx(d,"arch") if ix[d]+4<=len(t) else None],G,TH,[0]])[0][0]
        b.close(); print("   ",round(time.time()-a,1),"s",flush=True)
finally: srv.terminate()
json.dump(dict(m=m,days=days,g=M["g"],th=M["th"],pred=pred,truth=tr,temp={d:T.get(d,{}) for d in sorted(T)}),gzip.open(H+f"out{'S' if ST else ''}_{m}.json.gz","wt"))
