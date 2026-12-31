"""pictures of the new page: shot.py <site> <map> <scenario> <prefix> <map|card|list|key|far> <lat,lon,zoom> [name]"""
import sys; sys.path.insert(0,"bin"); from page import *
site,m,sc,pre=sys.argv[1:5]
with page(site,m,sc,today=True) as g:
    g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())")
    for w in sys.argv[5:]:
        what,at=w.split(":"); y,x,z=map(float,at.split(","))
        g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[x,y,z]); quietly(g,8000)
        if what=="list": g.get_by_text("List creeks",exact=False).first.click(); g.wait_for_timeout(1500)
        if what=="key": g.get_by_text("Colours, legend",exact=False).first.click(); g.wait_for_timeout(900)
        if what=="card":
            b=g.evaluate("()=>{const c=__O.map.getContainer().getBoundingClientRect();return [c.left+c.width/2,c.top+c.height/2]}"); g.mouse.click(*b); g.wait_for_timeout(2500); g.evaluate("()=>{const e=document.querySelector('.sh-pop,.sh-sheet');const h=document.querySelector('.sh-pop .sh-grab');if(h)h.click()}"); g.wait_for_timeout(700)
        g.screenshot(path=f"shots/{pre}-{what}.png")
        if what in("list","card"): print(g.evaluate("(()=>{const e=document.querySelector('.cl-now');const n=document.getElementById('td-note'),b=document.querySelector('.td-box');return JSON.stringify({list:e&&e.textContent,note:n&&n.textContent,foot:(document.querySelector('.cl-foot')||{}).innerText,box:b&&b.innerText})})()")[:1500])
        if what=="list": g.reload() if False else None
    print(pre,g.evaluate("(document.getElementById('td-note')||{}).textContent||''"),[e for e in g.err if "404" not in e][:3])
