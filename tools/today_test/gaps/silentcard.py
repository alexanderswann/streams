"""the card of an ordinary creek whose gauge has been silent for h hours, its last reading k times the usual: silentcard.py <site> <map> <gauge> <h> <k> <png>"""
import sys; sys.path.insert(0,"bin"); from page import *
st,m,s,h,k,out=sys.argv[1:7]
with page(st,m,"as",today=True) as g:
    g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())")
    r=g.evaluate("""([s,h,k])=>{const C=troutToday.core,X=C.X,S=C.L.S,f={...S.flow},G=X.g[X.gi.get(s)];let i=-1,b=0;for(const [j,q] of X.own)if(q===s&&!(X.f[j]&4)){i=j;break}
      const u=C.rate(i);f[s]=[(u.mine?u.mine.cfs/u.ratio:100)*k,Date.now()-h*36e5,0,(u.mine?u.mine.cfs/u.ratio:100)*k];C.digest({...S,flow:f});const R=C.rate(i),P=(window.MAP3D||{}).streams;return {i,src:R.src,unk:R.unk,ratio:R.ratio}}""",[s,float(h),float(k)]); print(r)
    p=json.load(open(f"root_{m}/out_props.json"))[str(r["i"])] if os.path.exists(f"root_{m}/out_props.json") else None
    if not p:
        t=open(f"root_{m}/output/{m}/map3d_data.js").read(); p=json.JSONDecoder().raw_decode(t,t.index("{"))[0]["streams"]["features"][r["i"]]; 
    c=p["geometry"]["coordinates"]; c=c[len(c)//2] if p["geometry"]["type"]=="LineString" else c[0][len(c[0])//2]
    g.evaluate("([x,y])=>__O.map.jumpTo({center:[x,y],zoom:15})",[c[0],c[1]]); quietly(g,8000)
    b=g.evaluate("()=>{const c=__O.map.getContainer().getBoundingClientRect();return [c.left+c.width/2,c.top+c.height/2]}"); g.mouse.click(*b); g.wait_for_timeout(2500)
    g.evaluate("()=>{const h=document.querySelector('.sh-pop .sh-grab');if(h)h.click()}"); g.wait_for_timeout(1200); g.screenshot(path=out); print(p["properties"].get("n"),g.err[:2])
