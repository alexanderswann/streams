# rivers of 300+ sq mi: what the card's head says of the water with today's box closed, on several dates : caution.py <map> <root folder>. None may be silent
import json,subprocess,sys,time,collections,re,datetime
from playwright.sync_api import sync_playwright
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "test_site"))
import stored  # noqa: E402  (no check asks the live services)
W="/Users/mac/Fishing/local/work.noindex/live-score"; m,root=sys.argv[1:3]; PORT=18992; R=root if root.startswith("/") else f"{W}/{root}"
s=open(f"{R}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; F=[f["properties"] for f in D["streams"]["features"]]; I=[i for i,p in enumerate(F) if p["a"]*.386102>=300]
srv=subprocess.Popen(["/Users/mac/miniconda3/bin/python3",f"{W}/wt9/scripts/serve.py",str(PORT),"--bind","127.0.0.1","--directory",f"{R}/output"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); tot=collections.Counter()
try:
  time.sleep(1.5)
  with sync_playwright() as p:
    b=p.chromium.launch(channel="chromium",headless=True,args=["--use-angle=metal","--ignore-gpu-blocklist", stored.ARG])
    for d in ("2026-12-30","2026-02-10","2026-08-20","2026-09-20","2026-10-25"):
        c=b.new_context(viewport={"width":375,"height":812}); g=c.new_page(); g.set_default_timeout(40000); g.clock.set_fixed_time(datetime.datetime.fromisoformat(d+"T15:00:00"))
        for h in ("api.waterdata.usgs.gov","waterservices.usgs.gov","api.open-meteo.com"): g.route(f"**/{h}/**",lambda r:r.abort())
        g.goto(f"http://127.0.0.1:{PORT}/{m}/stream_map.html#mode=fish&when=today",wait_until="domcontentloaded"); g.wait_for_function("window.troutToday&&troutToday.core.X")
        o=g.evaluate("([I,P])=>I.map((i,k)=>troutToday.core.headBox(i,P[k])[0].replace(/<[^>]*>/g,''))",[I,[F[i] for i in I]]); c.close()
        n=collections.Counter((x[:75] or "NOTHING") for x in o); print(m,d,len(I),"stretches:",n.most_common(6)); e=collections.Counter(F[i]["n"] for i,x in zip(I,o) if not x); print("     nothing on:",e.most_common(8)) if e else None
    b.close()
finally: srv.terminate()
