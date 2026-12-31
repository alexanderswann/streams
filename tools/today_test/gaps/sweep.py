"""every stretch of a map under one scenario, from the page's own code -> out/<tag>.csv; and pictures of the map in Today.  sweep.py <site> <map> <scenario> <tag> [lat,lon,zoom,name ...]"""
import sys, pandas as pd
sys.path.insert(0, "/Users/mac/Fishing/local/work.noindex/live-score-gaps/bin")
from page import *
site, m, sc, tag, *V = sys.argv[1:]
JS = """()=>{const C=troutToday.core,X=C.X,L=C.L,o=[];for(let i=0;i<X.n;i++){const R=C.rate(i),u=X.wt[i]?C.usualRate(i,L.h):null;if(!R){o.push([i]);continue}
 const V=C.riverOf(R),w=C.waterWarn(R,{});o.push([i,R.rating,u,R.src,R.tsrc,R.held?1:0,R.tw?1:0,R.site||null,R.mine?1:0,V?V.s:null,V?V.mi:null,V?V.warn:null,V&&(V.R.hi<.92||V.R.rise>.15&&V.R.pc>60)?1:0,R.ratio,R.hi,R.low,R.sT,R.ice,R.T*1.8+32,R.kind,w?w[0]:null,w?w[1]:'',C.quietAt(i,L.h),C.bigAt(i,L.h,{}),R.N.n||null,R.N.mi||null,R.sq])}return o}"""
with page(site, m, sc, today=True) as g:
    r = g.evaluate(JS); d = pd.DataFrame(r, columns="i rating usual src tsrc held tw site mine rv rvmi rvwarn rvhigh ratio hi low sT ice TF kind w warn quiet big ngauge near sq".split()); d.to_csv(f"{H}/out/{tag}.csv", index=False)
    print(tag, len(d), "no rating", d.rating.isna().sum(), d.src.value_counts().to_dict(), d.tsrc.value_counts().to_dict(), "live gauges", g.evaluate("troutToday.core.L.rows.length"), "iced", g.evaluate("troutToday.core.L.iced.filter(a=>a[1]).length"), "err", g.evaluate("troutToday.core.L.S.err"))
    for v in V:
        y, x, z, n = v.split(","); g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})", [float(x), float(y), float(z)]); g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())"); quietly(g, 9000); g.wait_for_timeout(400); g.screenshot(path=f"{H}/shots/{tag}-{n}.png")
    print("errors", g.err[:6])
