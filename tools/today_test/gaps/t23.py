"""T2 and T3 in the test browser: t23.py <map> <scenario> <tag>: every stretch before (as the page is) and after (FIX), and the colour the map holds"""
import sys, json, os, pandas as pd
sys.path.insert(0,"bin"); from page import *; import fix
m,sc,tag=sys.argv[1:4]; arms=json.load(open(f"out/arms_{m}.json"))
JS="""()=>{const SL=(__O.map.getSource('streams').vectorLayerIds||['streams'])[0];const C=troutToday.core,X=C.X,o=[];for(let i=0;i<X.n;i++){const R=C.rate(i),s=__O.map.getFeatureState({source:'streams',sourceLayer:SL,id:i})||{};o.push(R?[i,R.rating,R.src,R.held?1:0,R.lost?1:0,R.r,R.hi,R.low,R.sQ,s.td==null?null:s.td,R.big]:[i])}return o}"""
def add(t): return (fix.js(t) if "map_today" in t or "troutToday" in t else t).replace("<head>","<head><script>window.__ARMS="+json.dumps(arms)+"</script>",1)
with page("online",m,sc,today=True,js=add) as g:
    pd.DataFrame(g.evaluate(JS),columns="i rating src held lost r hi low sQ td big".split()).to_csv(f"out/{tag}.csv",index=False); print(tag,"errors",[e for e in g.err][:4])
    if len(sys.argv)>4:
        y,x,z=map(float,sys.argv[4].split(",")); g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[x,y,z]); g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())"); quietly(g,8000); g.wait_for_timeout(300); g.screenshot(path=f"shots/{tag}.png")
