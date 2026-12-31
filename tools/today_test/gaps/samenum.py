"""too high to fish today: for every red stretch the same number on the map (feature state), on the card (its box, its sum) and in the list; no estimate red; the creek list's end.
samenum.py <site> <map> [scenario, as day:2026-04-08]"""
import sys; sys.path.insert(0,"/Users/mac/Fishing/local/work.noindex/live-score-gaps/bin"); from page import *
st,m=sys.argv[1:3]; s=open(f"root_{m}/output/{m}/map3d_data.js").read(); S=json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"]; mi=json.load(open(f"out/mi_{m}.json")); P=[[f["properties"].get(k) for k in ("n","fs","a","shut")] for f in S]
JS="""P=>{const T=troutToday,C=T.core,L=C.L,X=C.X,M=__O.map,o=[];for(let i=0;i<P.length;i++){const s=M.getFeatureState({source:'vt',sourceLayer:'streams',id:i}),hi=s&&s.hi===1,R=(hi||T.high(i))?C.rate(i):null;if(!R)continue;const [n,fs,a]=P[i],e=document.createElement('div');e.innerHTML=C.html({n,fs,a},i);
 const box=e.querySelector('.td-h>i'),tx=e.querySelector('.td-h').innerText||e.querySelector('.td-h').textContent,w=(e.querySelector('.td-warn')||{}).textContent||'',V=C.riverOf(R);
 o.push([i,n,fs,hi?1:0,T.high(i)?1:0,s.td,T.scored(fs,i),box.textContent,box.className,(/= (\\d+) today/.exec(tx)||[])[1],/too high to fish/.test(tx)?1:0,/dangerous/.test(w)?1:0,R.src,V?V.s:X.own.get(i),R.mine?1:0,C.fishes(R)])}return [o,L.high.size,getComputedStyle(document.body).color]}"""
with page(st,m,sys.argv[3] if len(sys.argv)>3 else "as",today=True) as g:
    g.wait_for_function("()=>troutToday.core.L&&troutToday.core.L.high",timeout=60000); r,n,_=g.evaluate(JS,P); er=[e for e in g.err if "404" not in e][:3]
bad=[x for x in r if not(x[3]==1 and x[4]==1 and x[8]=="qh" and x[10]==1 and x[11]==1 and x[7]==f"{round(x[15]+1e-9)}%" and abs(x[5]*100-x[15])<.051 and x[12] in("here","river") and abs(x[6]-x[2]*x[15]/100)<.06 and x[9] is not None and abs(int(x[9])-x[6])<=.51)]
over=[x for x in r if x[15]>14 or x[9] is None or int(x[9])>=15]; cap=[x for x in r if x[15]==14]; wrong=[x for x in cap if x[7]!="14%" or int(x[9])!=int(x[2]*14/100+.5)]
print(m,"over 14 % or 15 and more:",len(over),"| at the cap:",len(cap),"stretches,",round(sum(mi[x[0]] for x in cap),1),"mi | the card's sum wrong at the cap:",len(wrong),[(x[1],x[2],x[7],x[9]) for x in wrong[:3]])
print(m,"red",len(r),"stretches,",round(sum(mi[x[0]] for x in r),1),"mi | not the same everywhere:",len(bad),bad[:3],"| errors",er)
by={}
for x in r: by.setdefault((x[13]),[]).append(x)
for s_,v in sorted(by.items()):
    q=[round(x[15],1) for x in v if x[14]]; z=[round(x[15],1) for x in v if not x[14]]
    if q and z: print("   gauge",s_,v[0][1],"at the gauge",sorted(set(q)),"along the river",min(z),"to",max(z))
