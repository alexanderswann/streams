import sys; sys.path.insert(0,"bin"); from page import *
st,m,h,k=sys.argv[1:5]; y,x=map(float,sys.argv[5].split(","))
with page(st,m,"as",today=True) as g:
    g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())"); g.evaluate("([x,y])=>__O.map.jumpTo({center:[x,y],zoom:15})",[x,y]); quietly(g,8000)
    g.evaluate("([h,k])=>{const C=troutToday.core,X=C.X,S=C.L.S,f={};for(const s in S.flow){const v=S.flow[s].slice(),q=X.g[X.gi.get(s)];v[1]=Date.now()-h*3600e3;if(q&&(q.reg||[...X.rv.values()].some(r=>r[0]===s))){v[0]*=k;if(v[3]!=null)v[3]*=k}f[s]=v}C.digest({...S,flow:f})}",[float(h),float(k)])
    b=g.evaluate("()=>{const c=__O.map.getContainer().getBoundingClientRect();return [c.left+c.width/2,c.top+c.height/2]}"); g.mouse.click(*b); g.wait_for_timeout(2500); g.evaluate("()=>{const h=document.querySelector('.sh-pop .sh-grab');if(h)h.click()}"); g.wait_for_timeout(700); g.screenshot(path=f"shots/{sys.argv[6]}.png")
