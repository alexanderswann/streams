"""cards of chosen stretches on a phone page, stored answers.  look.py <site> <map> <scenario> <prefix> <lat,lon | row> ..."""
import sys, pandas as pd
sys.path.insert(0, "/Users/mac/Fishing/local/work.noindex/live-score-gaps/bin")
from page import *
site, m, sc, pre, *W = sys.argv[1:]
d = pd.read_csv(f"{H}/packs/{m}_idx.csv", index_col=0, low_memory=False)
P = "document.querySelector('.maplibregl-popup-content')"
with page(site, m, sc) as g:
    for w in W:
        i = int((((d.y - float(w.split(",")[0])) ** 2 + (d.x - float(w.split(",")[1])) ** 2)).idxmin()) if "," in w else int(w); f = d.loc[i]
        g.evaluate("document.querySelectorAll('.maplibregl-popup-close-button').forEach(e=>e.click())"); g.evaluate("([x,y])=>__O.map.jumpTo({center:[x,y],zoom:15})", [f.x, f.y]); quietly(g)
        c = g.evaluate("([x,y])=>{const r=__O.map.getCanvas().getBoundingClientRect(),p=__O.map.project([x,y]);return [r.left+p.x,r.top+p.y]}", [f.x, f.y]); g.touchscreen.tap(*c)
        try: g.wait_for_function(f"()=>{P}&&{P}.innerText.length>40", timeout=5000)
        except Exception: print(f"## row {i}: no card"); continue
        g.wait_for_timeout(900); print(f"\n## [{sc}] row {i} {f.n} {f.a*.386102:.1f} sq mi fs {f.fs} at {f.y:.4f},{f.x:.4f}\n  CARD: " + g.evaluate(f"{P}.innerText").replace("\n", " | ")[:420]); g.screenshot(path=f"{pre}-{i}-a.png")
        if g.evaluate(f"()=>{{const e={P}.querySelector('.td-ask button');if(e)e.click();return !!e}}"):
            try: g.wait_for_function(f"()=>{P}.querySelector('.td-box .td-h,.td-box .td-load:not(:empty)')&&!/Getting today/.test({P}.innerText)", timeout=9000)
            except Exception: print("  (slow)")
            print("  WARN:", g.evaluate(f"[...{P}.querySelectorAll('.td-warn,.td-quiet')].map(e=>e.innerText)"), "\n  TODAY: " + g.evaluate(f"({P}.querySelector('.td-box')||{{}}).innerText||''").replace("\n", " | ")[:900])
            g.evaluate(f"()=>{{const e={P}.querySelector('.td-box');if(e)e.scrollIntoView({{block:'start'}})}}"); g.wait_for_timeout(200); g.screenshot(path=f"{pre}-{i}-b.png")
    print("errors", g.err[:6])
