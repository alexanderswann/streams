"""T1: every gauge at exactly its usual for the date, 24 half-months: the live number against the calendar's x the mark for usual flow. -> out/atusual_<tag>.npz.  atusual.py <site> <map> <tag> [changed map_today.js]"""
import sys, numpy as np
sys.path.insert(0, "/Users/mac/Fishing/local/work.noindex/live-score-gaps/bin")
from page import *
import fix; js_ = fix.js(open(f'{H}/online/' + sys.argv[2] + '/stream_map.html').read()) and fix.js
site, m, tag = sys.argv[1:4]
JS = """()=>{const C=troutToday.core,X=C.X,out=[];for(let h=0;h<24;h++){const day=`2026-${String((h>>1)+1).padStart(2,'0')}-${h%2?'23':'08'}`,f={};
  X.g.forEach(g=>{const n=X.D.pc.length,k=X.D.pc.indexOf(50),v=10**(g.yr+g.q[h*n+k]/100);f[g.s]=[v,0,0,v]});
  C.digest({day,t:0,flow:f,temp:{},now:{},wx:null,err:[]});const r=[],u=[],a=[];for(let i=0;i<X.n;i++){const R=C.rate(i);if(!R){r.push(-1);u.push(-1);a.push('0');continue}const V=C.riverOf(R),w=V&&(V.R.hi<.92||(V.R.rise>.15&&V.R.pc>60));
   r.push(Math.round(10*R.rating/R.sL*1));u.push(Math.round(10*C.usualRate(i,h)));a.push(w?'1':R.src==='here'?'2':R.src==='river'?'3':R.src==='near'?'4':'5')}out.push([r,u,a.join('')])}return out}"""
JS = JS.replace("10*R.rating/R.sL*1", "10*R.rating")
with page(site, m, "as", today=True, js=js_) as g:
    o = g.evaluate(JS); np.savez_compressed(f"{H}/out/atusual_{tag}.npz", r=np.array([x[0] for x in o], "int16"), u=np.array([x[1] for x in o], "int16"), a=np.array([[int(c) for c in x[2]] for x in o], "int8")); print(tag, g.err[:3])
