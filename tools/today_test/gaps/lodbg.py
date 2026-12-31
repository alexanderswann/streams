import sys; sys.path.insert(0,"bin"); from page import *
m=sys.argv[1]
with page("site",m,"busy",today=True) as g:
    J="""(P)=>{const M=__O.map,X=troutToday.core.X,D=X.D.lo;const q=M.querySourceFeatures('vt',{sourceLayer:'streams-lo'});const by=new Map();q.forEach(f=>{const k=D.k.map(k=>f.properties[k]==null?'':String(f.properties[k])).join('|');by.set(k,(by.get(k)||0)+1)});
     const miss=D.v.filter(([k])=>!by.has(k));const near=k=>{const a=k.split('|');let best=null,bn=-1;for(const c of by.keys()){const b=c.split('|');if(b[D.k.indexOf('d')]!==a[D.k.indexOf('d')])continue;const n=a.filter((v,i)=>v===b[i]).length;if(n>bn){bn=n;best=c}}return [bn,best]};
     return JSON.stringify({z:M.getZoom(),keys:D.k,n:D.v.length,miss:miss.length,ex:miss.slice(0,3).map(([k,i])=>[k,i.slice(0,2),near(k)])},null,1)}"""
    for c in sys.argv[2:]:
        y,x,z=map(float,c.split(",")); g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[x,y,z]); quietly(g,9000); print(m,c,g.evaluate(J)[:1800])
