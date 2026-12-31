import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
site,m,sc,out=sys.argv[1:5]
with page(site,m,sc,today=True) as g:
    pd.DataFrame(g.evaluate("()=>{const C=troutToday.core,o=[];for(let i=0;i<C.X.n;i++){const R=C.rate(i);if(R)o.push([i,R.rating,R.held?1:0,R.src,R.cfs,R.unk||0])}return o}"),columns="i r held src cfs unk".split()).to_csv(out,index=False)
    if site=="site" and m=="lexington_va": print(g.evaluate("()=>{const C=troutToday.core,o=[];for(let i=0;i<C.X.n;i+=7){const R=C.rate(i);if(R&&R.unk===1){const h=C.html({n:'X Creek',fs:50,a:5,x:-79,y:38},i,0);if(/\\d%/.test(h))o.push(h.replace(/<[^>]*>/g,' ').replace(/ +/g,' ').slice(0,700))}}return o.slice(0,2)}"))
