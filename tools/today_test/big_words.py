# every reach of 100+ sq mi, all half-months: the page's own words for its water, before any of today's numbers: big_words.py <map> <root folder>
import json,subprocess,sys,time,collections
from playwright.sync_api import sync_playwright
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "test_site"))
import stored  # noqa: E402  (no check asks the live services)
W="/Users/mac/Fishing/local/work.noindex/live-score"; m,root=sys.argv[1:3]; PORT=18993; R=root if root.startswith("/") else f"{W}/{root}"
s=open(f"{R}/output/{m}/map3d_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]; F=[f["properties"] for f in D["streams"]["features"]]
srv=subprocess.Popen(["/Users/mac/miniconda3/bin/python3",f"{W}/wt9/scripts/serve.py",str(PORT),"--bind","127.0.0.1","--directory",f"{R}/output"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
  time.sleep(1.5)
  with sync_playwright() as p:
    b=p.chromium.launch(channel="chromium",headless=True,args=["--use-angle=metal","--ignore-gpu-blocklist", stored.ARG]); g=b.new_page(); g.set_default_timeout(60000)
    for h in ("api.waterdata.usgs.gov","waterservices.usgs.gov","api.open-meteo.com"): g.route(f"**/{h}/**",lambda r:r.abort())
    g.goto(f"http://127.0.0.1:{PORT}/{m}/stream_map.html#mode=fish&when=today",wait_until="domcontentloaded"); g.wait_for_function("window.troutToday&&troutToday.core.X")
    I=[i for i,p_ in enumerate(F) if p_["a"]*.386102>=100]; o=g.evaluate("I=>{const C=troutToday.core;return I.map(i=>[...Array(24).keys()].map(h=>C.bigAt(i,h)*10+C.quietAt(i,h)))}",I); b.close()
finally: srv.terminate()
N={1:"just under the line",2:"below a dam, not known",3:"below a dam, today's flow",4:"side arm",5:"below a diversion"}
for lo,hi in ((100,500),(500,1e9)):
    k=[j for j,i in enumerate(I) if lo<=F[i]["a"]*.386102<hi]; c=collections.Counter(); silent=collections.Counter()
    for j in k:
        for h in range(24):
            v=o[j][h]; w="big" if v>=10 else N.get(v%10,"nothing"); c[w]+=1
            if w=="nothing" or w.startswith("just"): silent[F[I[j]]["n"] or "unnamed"]+=1
    n=len(k)*24 or 1; print(m,f"{lo}+ sq mi: {len(k)} stretches;",{a:f"{100*x/n:.0f} %" for a,x in c.most_common()}); print("    no strong word, stretch x half-months:",silent.most_common(9))

json.dump([[F[i]["n"],F[i]["a"]*.386102,F[i].get("x"),F[i].get("y"),o[j]] for j,i in enumerate(I)],open(f"{W}/today2/bigall_{m}.json","w"))
