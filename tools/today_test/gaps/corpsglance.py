"""Today is off, a card is opened: the card's head before and with the Corps, while USGS turns the page away; then "today's numbers" are opened too: still one request. corpsglance.py <before> <with> <map> <gauge> <png>"""
import sys; sys.path.insert(0,"bin"); from page import *
a_,b_,m,s,out=sys.argv[1:6]
for st in (a_,b_):
  for sc in ("as","busy"):
    n0=len([u for u in quiet.given if "usace" in u])
    with page(st,m,sc) as g:
        g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())")
        g.evaluate("()=>troutToday.core.look()"); g.wait_for_timeout(1500); i=g.evaluate("s=>{const X=troutToday.core.X;for(const [j,q] of X.own)if(q===s)return j;return -1}",s)
        t=open(f"root_{m}/output/{m}/map3d_data.js").read(); p=json.JSONDecoder().raw_decode(t,t.index("{"))[0]["streams"]["features"][i]; c=p["geometry"]["coordinates"]; c=c[len(c)//2] if p["geometry"]["type"]=="LineString" else c[0][len(c[0])//2]
        g.evaluate("([x,y])=>__O.map.jumpTo({center:[x,y],zoom:15})",[c[0],c[1]]); quietly(g,8000); b=g.evaluate("()=>{const c=__O.map.getContainer().getBoundingClientRect();return [c.left+c.width/2,c.top+c.height/2]}"); g.mouse.click(*b); g.wait_for_timeout(2500)
        print(st,"USGS",{"as":"answers","busy":"busy"}[sc],"|",g.evaluate("()=>[...document.querySelectorAll('.sh-pop .td-warn,.sh-pop .td-quiet')].map(e=>e.innerText.replace(/\\s+/g,' ')).join(' || ')")[:300],"| Corps:",len([u for u in quiet.given if "usace" in u])-n0)
        if st==b_ and sc=="busy":
            g.screenshot(path=out); g.evaluate("()=>{PK=0}") if 0 else None
            print("   box opened too:",g.evaluate("()=>{const a=[...document.querySelectorAll('.sh-pop a,.sh-pop button')].find(e=>/today/i.test(e.innerText));if(a)a.click();return a?a.innerText.slice(0,60):null}")); g.wait_for_timeout(3000); print("   requests:",len([u for u in quiet.given if "usace" in u])-n0, g.evaluate("()=>[...document.querySelectorAll('.td-h')].map(e=>e.innerText.replace(/\\s+/g,' ')).join('|')")[:200])
        e=[e for e in g.err if "429" not in e and "left alone" not in e and "Failed to load" not in e]; print("   errors",e[:3]) if e else None
