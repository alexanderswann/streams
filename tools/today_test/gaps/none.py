"""not known today: every gauge taken away in turn, all of them, 'busy' (nothing at all), and the last reading kept and high: miles below dams whose colour or number rests on "usual" alone (must be 0),
and ordinary creeks' miles with an estimate, before and after. In the page's own code; the colour by the map's own expression on each stretch.   none.py <site> <map> <tag>"""
import sys; sys.path.insert(0,"bin"); from page import *
site,m,tag=sys.argv[1:4]
JS="""()=>{const T=troutToday,C=T.core,X=C.X,F=__MI,out=[],K=JSON.parse(JSON.stringify(C.L.S)),live=Object.keys(K.flow).filter(s=>X.gi.has(s));
 const lo=new Map((X.D.lo||[]).flatMap(([d,h,q])=>q.map(i=>[i,1])));
 const run=(name,S)=>{C.digest(S);const o={name,dam:0,bad:0,badn:0,unk1:0,unk2:0,nat:0,near:0,here:0,usual:0,natunk:0};
  for(let i=0;i<X.n;i++){const R=C.rate(i);if(!R)continue;const mi=F[i],held=R.held;if(held){o.dam+=mi;if(R.src==='usual'){const s=T.scored(50,i),h=__cards&&i%__cards===0?C.html({n:'X Creek',fs:50,a:5,x:-79,y:38},i,0):'';
      if(R.unk!==1||s!==-1)o.bad+=mi;if(h&&(/\\d%/.test(h)||/if usual/.test(h)))o.badn++;}
     }else{o.nat+=mi;o[R.src]=(o[R.src]||0)+mi;if(R.unk)o.natunk+=mi}
   if(R.unk)o['unk'+R.unk]+=mi}
  return o};
 const cl=f=>Object.assign(JSON.parse(JSON.stringify(K)),f);
 out.push(run('as',cl({})));for(const s of live){const S=cl({});delete S.flow[s];out.push(run(s,S))}
 out.push(run('all away',cl({flow:{}})));out.push(run('busy, nothing at all',{day:K.day,t:Date.now(),flow:{},temp:{},now:{},wx:null,err:['everything']}));out.push(run('kept',cl({kept:1})));C.digest(K);return out}"""
import pandas as pd
P=pd.read_json(f"{site}/{m}/mi.json") if os.path.exists(f"{site}/{m}/mi.json") else None
with page(site,m,"as",today=True) as g:
    g.evaluate("m=>{window.__MI=m;window.__cards=7}",json.load(open(f"out/mi_{m}.json"))); o=pd.DataFrame(g.evaluate(JS)).fillna(0).round(1); o.to_csv(f"out/none_{tag}.csv",index=False); q=o.iloc[1:-3]
    print(tag,"stretch check |",len(q),"gauges one by one | miles below dams on 'usual' alone with a number or a place in the list: most",o.bad.max(),"| cards of them with a number:",int(o.badn.sum())); print(o[o.name.isin(["as","all away","busy, nothing at all","kept"])].to_string(index=False))
    print("  natural creeks' estimate with one gauge away: least",(q.near+q.here).min(),"of",o.near[0]+o.here[0],"| errors",g.err[:4])
