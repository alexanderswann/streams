import sys; sys.path.insert(0,"bin"); from page import *; import pandas as pd
site,m,sc,out=sys.argv[1:5]
with page(site,m,sc,today=True) as g:
    pd.DataFrame(g.evaluate("()=>{const C=troutToday.core,o=[];for(let i=0;i<C.X.n;i++){const R=C.rate(i);if(R){const w=C.waterWarn(R,{n:'X Creek',a:R.sq/.386102}),h=C.L.h;o.push([i,R.rating,R.held?1:0,R.src,R.cfs,R.unk||0,w?w[0]:-1,w?w[1]:'',C.quietAt(i,h),C.careLine(i,R,{n:'X Creek',a:R.sq/.386102})?1:0])}}return o}"),columns="i r held src cfs unk w words quiet care".split()).to_csv(out,index=False)
