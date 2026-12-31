"""the zoomed-out small lines that look "not known today": by the new field (w) and by all they carry (as before).  lod.py <site> <map> <scenario> lat,lon,zoom ..."""
import sys; sys.path.insert(0,"bin"); from page import *
st,m,sc=sys.argv[1:4]
J="""()=>{const M=__O.map,X=troutToday.core.X,L=troutToday.core.L,D=X.D.lo,no=i=>!L||!L.none||L.none.has(i),b=M.getBounds(),q=M.querySourceFeatures('vt',{sourceLayer:'streams-lo'}),old=new Set(D.v.filter(([,r])=>r.some(no)).map(v=>v[0]));
 const lod=MAP3D.tiles.lod||[],G=lod.map(t=>{let v=0;return t.split(',').map(d=>v+=parseInt(d,36))}),W=new Set(G.map((r,n)=>r.some(no)?n+1:0).filter(Boolean)),seen=new Set(),o={all:0,by_w:0,by_all:0,only_old:0,only_w:0};
 q.forEach(f=>{const id=JSON.stringify(f.geometry.coordinates);if(seen.has(id))return;seen.add(id);let s=0;(f.geometry.type==='LineString'?[f.geometry.coordinates]:f.geometry.coordinates).forEach(c=>{for(let i=1;i<c.length;i++)if(c[i][1]>b.getSouth()&&c[i][1]<b.getNorth()&&c[i][0]>b.getWest()&&c[i][0]<b.getEast())s+=Math.hypot((c[i][0]-c[i-1][0])*54.5,(c[i][1]-c[i-1][1])*69)});
  const a=W.has(f.properties.w||0),k=old.has(D.k.map(k=>f.properties[k]==null?'':String(f.properties[k])).join('|'));o.all+=s;if(a)o.by_w+=s;if(k)o.by_all+=s;if(k&&!a)o.only_old+=s;if(a&&!k)o.only_w+=s});
 const e=troutToday.none();return [Math.floor(M.getZoom()),Object.fromEntries(Object.entries(o).map(([k,v])=>[k,Math.round(10*v)/10])),lod.length,W.size,JSON.stringify(e).length]}"""
with page(st,m,sc,today=True) as g:
    for c in sys.argv[4:]:
        y,x,z=map(float,c.split(",")); g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[x,y,z]); quietly(g,9000); print(m,sc,g.evaluate(J)); g.screenshot(path=f"shots/lod-{st}-{m}-{sc.split(':')[0]}-{int(z)}.png")
    print("errors",[e for e in g.err if "404" not in e and "429" not in e and "busy" not in e][:4])
