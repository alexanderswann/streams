"""the card on the river at a gauge while USGS turns the page away and the Corps answers: corpscard.py <site> <map> <gauge> <png>; and the numbers on it"""
import sys; sys.path.insert(0,"bin"); from page import *
st,m,s,out=sys.argv[1:5]
with page(st,m,"busy",today=True) as g:
    g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())")
    i=g.evaluate("s=>{const X=troutToday.core.X;for(const [j,q] of X.own)if(q===s)return j;return -1}",s); print(i,g.evaluate("i=>{const R=troutToday.core.rate(i);return [R.src,R.unk,R.mine&&R.mine.cfs,R.mine&&R.mine.corps]}",i))
    t=open(f"root_{m}/output/{m}/map3d_data.js").read(); p=json.JSONDecoder().raw_decode(t,t.index("{"))[0]["streams"]["features"][i]
    c=p["geometry"]["coordinates"]; c=c[len(c)//2] if p["geometry"]["type"]=="LineString" else c[0][len(c[0])//2]
    g.evaluate("([x,y])=>__O.map.jumpTo({center:[x,y],zoom:15})",[c[0],c[1]]); quietly(g,8000)
    b=g.evaluate("()=>{const c=__O.map.getContainer().getBoundingClientRect();return [c.left+c.width/2,c.top+c.height/2]}"); g.mouse.click(*b); g.wait_for_timeout(2500)
    g.evaluate("()=>{const h=document.querySelector('.sh-pop .sh-grab');if(h)h.click()}"); g.wait_for_timeout(1200); g.screenshot(path=out)
    print(p["properties"].get("n"),"|",g.evaluate("()=>[...document.querySelectorAll('.td-h,.td-warn,.td-t,.td-f')].map(e=>e.innerText.replace(/\\s+/g,' ')).join(' || ')")[:1500]); print([e for e in g.err if "429" not in e and "left alone" not in e and "Failed to load" not in e][:4]); print("requests to the Corps",len([u for u in quiet.given if "usace" in u]))
