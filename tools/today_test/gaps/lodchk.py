"""the zoomed-out lines below dams: which ones the page grays when nothing is known, and which of them shouldn't be. lodchk.py <site> <map>  (tiles.dam_groups against today_data's own marks)"""
import sys; sys.path.insert(0,"bin"); from page import *
st,m=sys.argv[1:3]; mi=open(f"out/mi_{m}.json").read()
JS="()=>{const mi="+mi+""",C=troutToday.core,X=C.X,L=C.L,g=((MAP3D.tiles||{}).lod||[]).map(t=>{let v=0;return t.split(',').map(d=>v+=parseInt(d,36))}),held=i=>X.f[i]%8&4,no=i=>L.none&&L.none.has(i);let bad=0,inG=0,wrong=0,n=0;const grp=g.map(q=>{const gray=q.some(no),b=q.filter(i=>!no(i)),h=q.filter(i=>!held(i));const s=a=>a.reduce((t,i)=>t+(mi[i]||0),0);inG+=s(q);wrong+=s(h);if(gray){bad+=s(b);n+=b.length}return [q.length,+s(q).toFixed(1),gray?1:0,+s(h).toFixed(1)]});
 const has=new Set(g.flat());let out=0;for(let i=0;i<X.D.n0;i++)if(held(i)&&!has.has(i))out+=mi[i]||0;return {groups:grp,in_groups:+inG.toFixed(1),not_below_a_dam:+wrong.toFixed(1),gray_though_known:+bad.toFixed(1),stretches:n,held_outside_groups:+out.toFixed(1)}}"""
with page(st,m,"as",today=True) as g: print(st,json.dumps(g.evaluate(JS)))
