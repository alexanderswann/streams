"""the odd cases of 'not known today' in the page itself: while loading, numbers that don't load, a kept high reading, a past day, one own gauge silent on an ordinary creek, and the zoomed-out lines that share a dammed creek's look"""
import sys,time; sys.path.insert(0,"bin"); from page import *
H="/Users/mac/Fishing/local/work.noindex/live-score-gaps"; m="lexington_va"
import subprocess
def raw(route=None, when="today", wait=None):
    pass
with page("site",m,"as",today=False) as g:
    # Today switched on: what the map holds at once, before any answer
    r=g.evaluate("""async()=>{const M=__O.map,o={};const T=troutToday;const real=gaugeLive.latest;let go;const hold=new Promise(f=>go=f);gaugeLive.latest=async s=>{await hold;return real(s)};
      const seen=[];const sfs=M.setFeatureState;const p=T.set(true,null);await new Promise(f=>setTimeout(f,2500));o.note=(document.getElementById('td-note')||{}).textContent;o.loading=T.note();o.scoredDam=[...Array(T.core.X.n).keys()].filter(i=>T.core.X.f[i]%8&4).slice(0,400).map(i=>T.scored(50,i)).filter(v=>v!==-1).length;
      go();await p;o.after=T.note();o.el=(document.getElementById('td-note')||{}).textContent;
      // the last reading kept, and high
      const C=T.core,K=JSON.parse(JSON.stringify(C.L.S)),X=C.X;K.kept=1;C.digest(K);let hi=-1;for(let i=0;i<X.n&&hi<0;i++){const R=C.rate(i);if(R&&R.unk===2&&R.held)hi=i}let hn=-1;for(let i=0;i<X.n&&hn<0;i++){const R=C.rate(i);if(R&&R.unk===2&&!R.held)hn=i}
      const tx=i=>i<0?'none':C.html({n:'X River',fs:50,a:900,x:-79,y:38},i,0).replace(/<[^>]*>/g,' ').replace(/ +/g,' ').slice(0,520);o.keptDam=tx(hi);o.keptNat=tx(hn);o.keptNote=T.note();
      // an ordinary creek whose own gauge is silent, and one without anything near
      const S=JSON.parse(JSON.stringify(K));delete S.kept;delete S.flow['02013000'];C.digest(S);const j=[...X.own].find(([i,s])=>s==='02013000');o.silent=j?tx(j[0]):'-';const N={...S,flow:{}};C.digest(N);o.usual=tx(j[0]);return o}""")
    for k,v in r.items(): print(f"{k}: {v}")
    print("errors",[e for e in g.err if "404" not in e][:4])
