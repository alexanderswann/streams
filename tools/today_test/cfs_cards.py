"""Vermont's cards with a flow in cfs, at phone size, the gauges' stored answers: cfs5.py <base url or folder with <map>/stream_map.html> [day as 2026-08-20] [times the readings]"""
import os,sys,json,re,datetime,threading,http.server,functools
from playwright.sync_api import sync_playwright
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","test_site")); import stored      # (no look asks the live services)
U=sys.argv[1]; day=sys.argv[2] if len(sys.argv)>2 else ""; X=float(sys.argv[3]) if len(sys.argv)>3 else 1.; W="/Users/mac/Fishing/local/work.noindex/live-score"; m="central_vt"; bad=[]; tag=(day or "now")+(f"x{X:g}" if X!=1 else "")
def ok(n,v,x=""): print(("ok    " if v else "FAIL  ")+n,str(x)[:700],flush=True); (None if v else bad.append(n))
if U[0]=="/":
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(s,*a): pass
        def do_GET(s):      # parts of a file, as the map tiles ask for them
            r=re.match(r"bytes=(\d+)-(\d*)$",s.headers.get("Range","")); f=s.translate_path(s.path)
            if not r or not os.path.isfile(f): return super().do_GET()
            n=os.path.getsize(f); x,y=int(r[1]),min(int(r[2] or n-1),n-1)
            with open(f,"rb") as h: h.seek(x); d=h.read(y-x+1)
            s.send_response(206); s.send_header("Content-Type",s.guess_type(f)); s.send_header("Content-Range",f"bytes {x}-{y}/{n}"); s.send_header("Content-Length",str(len(d))); s.end_headers()
            try: s.wfile.write(d)
            except (BrokenPipeError,ConnectionResetError): pass
        def copyfile(s,a,b):
            try: super().copyfile(a,b)
            except (BrokenPipeError,ConnectionResetError): pass
    sv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(H,directory=U)); threading.Thread(target=sv.serve_forever,daemon=True).start(); R0=U; U=f"http://127.0.0.1:{sv.server_port}/"
else: R0=f"{W}/rootM/output"
s=open(f"{R0}/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; F=[f["properties"] for f in D["streams"]["features"]]; F.sort(key=lambda f:0)
CLOSE="document.querySelectorAll('.maplibregl-popup-close-button').forEach(e=>e.click())"
with sync_playwright() as p:
    b=p.chromium.launch(channel="chromium",headless=True,args=["--use-angle=metal","--ignore-gpu-blocklist",stored.ARG],timeout=60000); g=b.new_context(viewport={"width":375,"height":812},device_scale_factor=2,has_touch=True,is_mobile=True,service_workers="block").new_page(); g.set_default_timeout(45000); err=[]; g.on("pageerror",lambda e:err.append(str(e)[:200]))
    def html(r): x=r.fetch(); r.fulfill(response=x,body=x.text().replace("O = o; M = o.map;","O = o; M = o.map; window.__O = o;"))
    if day:
        now=datetime.datetime.fromisoformat(day+"T15:00:00"); g.clock.set_fixed_time(now)
        def usgs(r):
            x=r.fetch()
            try: j=x.json()
            except Exception: return r.fulfill(response=x)
            for f in j.get("features",[]):
                q=f.get("properties",{})
                if "time" in q and "value" in q:
                    q["time"]=(now-datetime.timedelta(minutes=30)).astimezone().isoformat()
                    try: q["value"]=str(float(q["value"])*X)
                    except Exception: pass
            r.fulfill(response=x,json=j)
        g.route("**/api.waterdata.usgs.gov/**",usgs)
    g.route("**/stream_map.html*",html); g.goto(f"{U}{m}/stream_map.html",wait_until="domcontentloaded"); g.wait_for_function("window.__O&&window.creekRows"); g.wait_for_timeout(4500)
    def card(i,shot):
        f=F[i]; g.evaluate(CLOSE); g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[f["x"],f["y"],15.5]); g.wait_for_timeout(3000); q=g.evaluate("([x,y])=>{const p=__O.map.project([x,y]);return [p.x,p.y]}",[f["x"],f["y"]]); g.touchscreen.tap(*q); g.wait_for_timeout(2200)
        h=g.evaluate("()=>{const c=[...document.querySelectorAll('.maplibregl-popup-content')].pop(); return c?[(c.querySelector('.sh-name')||{}).innerText,[...c.querySelectorAll('.td-quiet,.td-warn')].map(e=>e.innerText)]:null}")
        g.evaluate("()=>{const c=[...document.querySelectorAll('.maplibregl-popup-content')].pop(); const b=c&&c.querySelector('.td-ask button'); b&&b.click()}"); g.wait_for_timeout(2500)
        t=g.evaluate("()=>{const c=[...document.querySelectorAll('.maplibregl-popup-content')].pop(); if(!c)return ''; const r=[...c.querySelectorAll('*')].filter(e=>/^Flow$/.test((e.innerText||'').trim())).pop(); r&&r.scrollIntoView({block:'center'}); return r?r.parentElement.innerText.replace(/\\s+/g,' '):c.innerText.slice(0,300)}"); g.wait_for_timeout(500); g.screenshot(path=f"{W}/t4out/shots/v5-{tag}-{shot}.png"); return h,t
    z=card(max((i for i,f in enumerate(F) if f.get("n") and "Brook" in f["n"] and f["a"]*.386<8),key=lambda i:F[i]["fs"]),"first"); print("      first:",str(z)[:300]); g.wait_for_function("window.troutToday&&troutToday.core.X",timeout=30000); g.wait_for_timeout(5000); print("      state:",g.evaluate("[!!troutToday.core.L,troutToday.core.L&&troutToday.core.L.rows.length]"))
    r=g.evaluate("""()=>(f=>troutToday.core.L?f():troutToday.core.withL(troutToday.core.look?.()||null,f))(()=>{const C=troutToday.core,X=C.X,o={clay:X.cl.size,figures:0,both:0,alone:X.fl.alone,untested:X.fl.untested,broken:0,looked:0,onclay:0,D:{}}; const sq=i=>10**(X.la[i]*.08-2)*.386102; for(let i=0;i<X.D.n0;i++){ if(X.ql[i]){o.figures++; if(X.cl.has(i))o.both++;} }
      const T={num:(R,s)=>s>16&&s<90&&R.cfr[1]<=4*R.cfr[0],big:(R,s)=>s>20&&s<60,brook:(R,s)=>s>5&&s<14,tiny:(R,s)=>s>1&&s<3}; for(let i=0;i<X.D.n0;i++){ const R=C.rate(i); if(!R)continue; o.looked++; const fig=R.cfs!=null&&!R.site; if(fig&&(!(R.cfs>=0)||!(R.cfr[0]<=R.cfs)||!(R.cfs<=R.cfr[1])))o.broken++; if(X.cl.has(i)&&!R.site&&R.cfs!=null)o.onclay++;
        const wide=fig&&R.cfr[1]>20*R.cfr[0]; if(wide&&!R.held)(o.D.wide=o.D.wide||[]).push(i); if(fig&&!R.held&&!wide)for(const k in T)if(T[k](R,sq(i)))(o.D[k]=o.D[k]||[]).push(i); if(X.cl.has(i)&&!R.site&&sq(i)>3)(o.D.clay=o.D.clay||[]).push(i); if(R.site&&R.mine)(o.D.gauge=o.D.gauge||[]).push(i); } for(const k in o.D)o.D[k]=[o.D[k].length,o.D[k]]; return o;})""")
    N={k:v[0] for k,v in r["D"].items()}; print("      stretches:",N); ok("figures: none on clay, none broken",r["both"]==0 and r["broken"]==0 and r["onclay"]==0 and r["alone"]==15 and r["untested"]==3.8 and r["clay"]>4000,{k:v for k,v in r.items() if k!="D"})
    pick=lambda k:next((i for i in r["D"][k][1] if F[i].get("n") and F[i].get("fs",0)>=(40 if k!="clay" else 0) and not F[i].get("shut")),r["D"][k][1][0]); S={}
    for k in ("num","big","brook","tiny","clay","wide","gauge"):
        if k in r["D"]: i=pick(k); S[k]=card(i,k); print(f"   {k}: {F[i].get('n')}, {F[i]['a']*.386:.1f} sq mi | head {S[k][0]} | {S[k][1][:620]}")
    num=re.compile(r"about [\d.,]+ cfs \(likely")
    ok("over 15 sq mi a number and its range where that is narrow",num.search(S["num"][1]),S["num"][1][:150]); ok("... and a wide range alone","cfs" in S["big"][1]); ok("under 15 sq mi the range alone",not num.search(S["brook"][1]) and " cfs" in S["brook"][1],S["brook"][1][:120]); ok("under 3.8 sq mi: untested, said",not num.search(S["tiny"][1]) and "untested on a creek this small" in S["tiny"][1]); ok("on clay: no figure, and why","cfs" not in S["clay"][1] and "Clay land" in S["clay"][1])
    "wide" in S and ok("a range over 20 times wide: no figure, and why"," cfs" not in S["wide"][1] and "our estimates are too far off" in S["wide"][1],S["wide"][1][:300]); late=day and "07"<=day[5:7]<="10"; ok("the clay line at the card's head from July to October only",any("Clay land" in t for t in (S["clay"][0] or ["",[]])[1])==bool(late) or any("High" in t or "high" in t for t in S["clay"][0][1]),S["clay"][0]); ok("no page errors",not err,err); b.close()
print("BAD:",bad); sys.exit(bool(bad))
