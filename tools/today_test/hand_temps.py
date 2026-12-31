"""the page's own water temperature against hand readings (Water Quality Portal) on creeks, the thermometer on the creek itself left out"""
import sys,json,time,subprocess,numpy as np,pandas as pd
from playwright.sync_api import sync_playwright
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "test_site"))
import stored  # noqa: E402  (no check asks the live services)
W="/Users/mac/Fishing/local/work.noindex/live-score"; m,root=sys.argv[1:3]; C=f"/Users/mac/Fishing/data/raw/{m}/_shared/cache/"
u=["ActivityStartDate","ActivityStartTime/Time","MonitoringLocationIdentifier","ResultMeasureValue","ResultMeasure/MeasureUnitCode"]
t=pd.read_csv(C+"wqp_result_temp.csv",usecols=u,dtype=str)[u]; t.columns=["date","time","site","v","unit"]; t=t[(t.date>="2023-01-12")&(t.date<="2026-12-10")]; t["v"]=pd.to_numeric(t.v,errors="coerce"); t["F"]=np.where(t.unit.str.contains("F",na=False),t.v,t.v*9/5+32); t=t[(t.F>31)&(t.F<95)]
s=pd.read_csv(C+"wqp_station_temp.csv",usecols=["MonitoringLocationIdentifier","LatitudeMeasure","LongitudeMeasure","MonitoringLocationTypeName"]); s.columns=["site","type","lat","lon"] if list(s.columns)[1].startswith("MonitoringLocationType") else s.columns
s=s.rename(columns={"MonitoringLocationIdentifier":"site","LatitudeMeasure":"lat","LongitudeMeasure":"lon","MonitoringLocationTypeName":"type"}); s=s[s.type.str.contains("Stream|River",na=False)].drop_duplicates("site").set_index("site")
t=t.groupby(["site","date"]).F.median().reset_index(); t=t[t.site.isin(s.index)]
x=open(f"{W}/{root}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(x,x.index("{"))[0]; F=D["streams"]["features"]; k=np.cos(np.radians(np.mean([f["properties"]["y"] for f in F]))); A_,B_,I_=[],[],[]
for n,f in enumerate(F):
    G_=f["geometry"]; L_=[G_["coordinates"]] if G_["type"]=="LineString" else G_["coordinates"]
    for c in L_:
        c=np.array(c,float)[:,:2]*[69*k,69]; A_.append(c[:-1]); B_.append(c[1:]); I_+= [n]*(len(c)-1)
A_,B_,I_=np.vstack(A_),np.vstack(B_),np.array(I_); V_=B_-A_; N_=np.maximum((V_**2).sum(1),1e-12); O_=[]
for a_,o_ in zip(s.index,np.c_[s.lon*69*k,s.lat*69]):
    u_=np.clip(((o_-A_)*V_).sum(1)/N_,0,1); d_=np.hypot(*(A_+u_[:,None]*V_-o_).T); j_=int(d_.argmin()); O_.append((a_,int(I_[j_]),float(d_[j_])))
near=pd.DataFrame(O_,columns=["site","i","mi"]).set_index("site"); t=t.join(near,on="site"); t=t[t.mi<.07]; t["sq"]=[F[int(j)]["properties"]["a"]*.386102 for j in t.i]
A=json.load(open(f"tt_{m}.json")); W0=A["wx"]; tm=W0[0]["time"]; ix={d:n for n,d in enumerate(tm)}; days=[]
for day,q in t.groupby("date"):
    n=ix[day]; r=range(n-10,n+1); y=tm[n-1]; days.append(dict(day=day,temp={a:v[y]*9/5+32 for a,v in A["T"].items() if y in v},wx=dict(t=[tm[j] for j in r],p=[dict(a=[w["temperature_2m_mean"][j] for j in r],ax=[w["temperature_2m_max"][j] for j in r],r=[0]*11,sn=[0]*11,cl=[None]*11,pr=[None]*11,pp=None,sun=[.5]*11) for w in W0]),q=[[int(a),float(b),float(c)] for a,b,c in zip(q.i,q.F,q.sq)]))
PORT=18996; srv=subprocess.Popen(["/Users/mac/miniconda3/bin/python3",f"{W}/wt9/scripts/serve.py",str(PORT),"--bind","127.0.0.1","--directory",f"{W}/{root}/output"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
  time.sleep(1.5)
  with sync_playwright() as p:
    b=p.chromium.launch(channel="chromium",headless=True,args=["--use-angle=metal","--ignore-gpu-blocklist", stored.ARG]); pg=b.new_page()
    for h in ("api.waterdata.usgs.gov","waterservices.usgs.gov","api.open-meteo.com"): pg.route(f"**/{h}/**",lambda r:r.abort())
    pg.goto(f"http://127.0.0.1:{PORT}/{m}/stream_map.html#mode=fish&when=today",wait_until="domcontentloaded"); pg.wait_for_function("()=>window.troutToday&&troutToday.core.L&&troutToday.core.L.byDrain",timeout=60000)
    o=pg.evaluate("""D=>{const C=troutToday.core,X=C.X,o=[];for(const d of D)for(const [i,F,sq] of d.q){const T=Object.assign({},d.temp),s=X.own.get(i);if(s)delete T[s];C.digest({day:d.day,t:0,flow:{},temp:T,now:{},wx:d.wx,err:[]});const R=C.rate(i);if(R)o.push([d.day,i,F,sq,R.T*9/5+32,R.usT*9/5+32,R.tsrc])}return o}""",days); b.close()
finally: srv.terminate()
d=pd.DataFrame(o,columns="day i F sq est us src".split()); d["e"]=(d.est-d.F).abs(); d["u"]=(d.us-d.F).abs(); d["b"]=d.est-d.F; mo=pd.to_datetime(d.day).dt.month; print(m,len(d),"readings",d.i.nunique(),"stretches",d.src.value_counts().to_dict())
for n,q in (("all",d),("under 5 sq mi",d[d.sq<5]),("5-30",d[(d.sq>=5)&(d.sq<30)]),("30+",d[d.sq>=30]),("Jun-Sep",d[mo.isin([6,7,8,9])]),("Oct-May",d[~mo.isin([6,7,8,9])])):
    if len(q)>5: print(f"  {n}: {len(q)} readings, estimate off {q.e.mean():.1f} F, the usual alone off {q.u.mean():.1f}; leans {q.b.mean():+.1f}; within 3 F {100*(q.e<=3).mean():.0f} %, within 5 F {100*(q.e<=5).mean():.0f} %")
h=d.F>=68; print("  readings of 68 F or more:",int(h.sum()),"warned from 66:",int((d.est[h]>=66).sum()),"| cooler ones warned:",int((d.est[~h]>=66).sum()),"of",int((~h).sum()))
