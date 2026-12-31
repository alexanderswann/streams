"""the card where a dam sets the water and nothing is known of today: which words on how many miles, and examples. smalldam.py <site> <map> [png of the first example]"""
import sys; sys.path.insert(0,"bin"); from page import *
st,m=sys.argv[1:3]; t=open(f"root_{m}/output/{m}/map3d_data.js").read(); F=json.JSONDecoder().raw_decode(t,t.index("{"))[0]["streams"]["features"]; P=[{k:f["properties"].get(k) for k in ("n","a","q","dr","dq","fl")} for f in F]; mi=json.load(open(f"out/mi_{m}.json"))
want=("Pedlar River","Moormans River","Stony Creek","Dry Run","Sucker Brook","Jackson River","Smith River","Snake River")
with page(st,m,"as",today=True) as g:
    r=g.evaluate("""([P,W,mi])=>{const C=troutToday.core,X=C.X,tx=h=>{const d=document.createElement('div');d.innerHTML=h;return (d.innerText||d.textContent).replace(/\\s+/g,' ')},o=[],n={},c={};for(let i=0;i<P.length;i++){const R=C.rate(i);if(!R||R.unk!==1)continue;const x=tx(C.html(P[i],i,false)),s=(x.match(/not known(.*?today\\.)/)||[0,x.slice(0,200)])[1],k=/^The dam/.test(s)?'days of water':/^A dam/.test(s)?'a dam, no size':'gauge silent or far';c[k]=(c[k]||0)+(mi[i]||0);if(W.includes(P[i].n)&&!(n[P[i].n+k]>0)){n[P[i].n+k]=1;o.push([P[i].n,i,tx(C.headBox(i,P[i])[0]),x.slice(0,760)])}}return {o,c}}""",[P,want,mi])
    print(m,{k:round(v,1) for k,v in r["c"].items()})
    for x in r["o"][:6]: print("*",x[0],x[1],"\n  HEAD:",x[2],"\n  BOX:",x[3])
    if len(sys.argv)>3:
        i=next(x[1] for x in r["o"] if x[0]==sys.argv[4]); c=F[i]["geometry"]["coordinates"]; c=c[len(c)//2] if F[i]["geometry"]["type"]=="LineString" else c[0][len(c[0])//2]
        g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())"); g.evaluate("([x,y])=>__O.map.jumpTo({center:[x,y],zoom:15})",[c[0],c[1]]); quietly(g,8000)
        b=g.evaluate("()=>{const c=__O.map.getContainer().getBoundingClientRect();return [c.left+c.width/2,c.top+c.height/2]}"); g.mouse.click(*b); g.wait_for_timeout(2500); g.evaluate("()=>{const h=document.querySelector('.sh-pop .sh-grab');if(h)h.click()}"); g.wait_for_timeout(1200); g.screenshot(path=sys.argv[3]); print(g.err[:3])
