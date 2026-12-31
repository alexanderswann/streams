import sys; sys.path.insert(0,"bin"); from page import *
with page("site","lexington_va","as",today=True) as g:
    g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())")
    g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[-79.97,37.80,11.6]); quietly(g,8000)
    g.get_by_text("List creeks",exact=False).first.click(); g.wait_for_timeout(2500); g.screenshot(path="shots/hi-list0.png")
    print(g.evaluate("()=>[...document.querySelectorAll('.cl-r')].map(e=>e.innerText.replace(/\\n/g,' | ')).slice(-6)"), g.evaluate("()=>[...document.querySelectorAll('.cl-r')].length"))
    g.evaluate("()=>{const e=document.querySelector('.cl-no');if(e)e.scrollIntoView({block:'center'})}"); g.wait_for_timeout(600); g.screenshot(path="shots/hi-list.png")
    for s in ("close","size"):
        g.evaluate("s=>{const e=[...document.querySelectorAll('select')].find(q=>[...q.options].some(o=>o.value==='close'));e.value=s;e.dispatchEvent(new Event('change',{bubbles:true}))}",s); g.wait_for_timeout(900)
        print(s,g.evaluate("()=>{const r=[...document.querySelectorAll('.cl-r')].map(e=>!!e.querySelector('.cl-no'));return [r.length,r.indexOf(true),r.lastIndexOf(false)]}"))
    g.evaluate("()=>streamFilter&&0"); g.evaluate("()=>{const i=document.querySelector('.sfr[data-k=fish] input');i.value=55;i.dispatchEvent(new Event('input',{bubbles:true}));i.dispatchEvent(new Event('change',{bubbles:true}))}"); g.wait_for_timeout(2500)
    print(g.evaluate("()=>document.querySelector('.sfr[data-k=fish] .sfv').textContent"))
    g.evaluate("()=>{const e=[...document.querySelectorAll('button')].find(b=>/Filter creeks/.test(b.innerText));if(e)e.click()}"); g.wait_for_timeout(1200); g.screenshot(path="shots/hi-filter.png")
    print([e for e in g.err if "404" not in e][:3])
