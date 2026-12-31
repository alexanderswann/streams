"""the pictures of a high day: map, key, cards, list, filter -> shots/hi-*.png"""
import sys; sys.path.insert(0,"bin"); from page import *
def go(g,y,x,z): g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[x,y,z]); quietly(g,8000)
def tap(g,name):
    b=g.evaluate("()=>{const c=__O.map.getContainer().getBoundingClientRect();return [c.left+c.width/2,c.top+c.height/2]}"); g.mouse.click(*b); g.wait_for_timeout(2500); g.evaluate("()=>{const h=document.querySelector('.sh-pop .sh-grab');if(h)h.click()}"); g.wait_for_timeout(700); g.screenshot(path=f"shots/hi-{name}.png")
    g.evaluate("()=>{const x=document.querySelector('.sh-pop .maplibregl-popup-close-button,.sh-pop [aria-label^=Close]');if(x)x.click()}"); g.wait_for_timeout(500)
with page("site","lexington_va","as",today=True) as g:
    g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())")
    go(g,37.87,-79.97,10.3); g.screenshot(path="shots/hi-map.png"); go(g,37.6,-79.6,7.6); g.screenshot(path="shots/hi-far.png")
    go(g,37.93018,-79.96038,15); tap(g,"card-jackson")
    R=g.evaluate("()=>{const C=troutToday.core,X=C.X;for(const i of C.L.high){const R=C.rate(i);if(R.mine&&X.own.get(i)==='02072000'){const q=__O.map.querySourceFeatures;return i}}return null}")
    s=open("root_lexington_va/output/lexington_va/map3d_data.js").read(); c=json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"][R]["geometry"]["coordinates"]; c=c[len(c)//2]; go(g,c[1],c[0],15); tap(g,"card-smith-gauge")
    go(g,37.87,-79.97,10.3); g.get_by_text("Colours, legend",exact=False).first.click(); g.wait_for_timeout(900); g.screenshot(path="shots/hi-key.png")
    print([e for e in g.err if "404" not in e][:3])
