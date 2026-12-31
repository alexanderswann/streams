import sys; sys.path.insert(0,"bin"); from page import *
m=sys.argv[1]; E=json.load(open(f"out/loexp_{m}.json"))
with page("site",m,"busy",today=True) as g:
    J="""([E])=>{const M=__O.map,D=troutToday.core.X.D.lo,z=Math.floor(M.getZoom()),b=M.getBounds(),q=M.querySourceFeatures('vt',{sourceLayer:'streams-lo'});const by=new Set(q.map(f=>D.k.map(k=>f.properties[k]==null?'':String(f.properties[k])).join('|')));
      const w=E.filter(e=>e[2]>z&&e[3]<=z&&e[4]>b.getSouth()&&e[4]<b.getNorth()&&e[5]>b.getWest()&&e[5]<b.getEast()),no=w.filter(e=>!by.has(e[1]));const S=new Set(w.map(e=>e[1])),seen=new Set();let look=0,all=0;q.forEach(f=>{const id=JSON.stringify(f.geometry.coordinates);if(seen.has(id))return;seen.add(id);let s=0;(f.geometry.type==='LineString'?[f.geometry.coordinates]:f.geometry.coordinates).forEach(c=>{for(let i=1;i<c.length;i++)if(c[i][1]>b.getSouth()&&c[i][1]<b.getNorth()&&c[i][0]>b.getWest()&&c[i][0]<b.getEast())s+=Math.hypot((c[i][0]-c[i-1][0])*54.5,(c[i][1]-c[i-1][1])*69)});all+=s;if(S.has(D.k.map(k=>f.properties[k]==null?'':String(f.properties[k])).join('|')))look+=s});
      return [z,w.length,no.length,no.slice(0,3),look,w.reduce((s,e)=>s+e[6],0),all]}"""
    for c in sys.argv[2:]:
        y,x,z=map(float,c.split(",")); g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[x,y,z]); quietly(g,9000); r=g.evaluate(J,[E]); print(m,f"zoom {r[0]}: {r[1]} small lines below dams in view, {r[2]} without a match",r[3],f"| look on {r[4]:.0f} mi, of them below dams about {r[5]:.0f}; all small lines in view {r[6]:.0f} mi")
