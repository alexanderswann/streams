import sys,json; sys.path.insert(0,"bin"); from page import *; import pandas as pd
d=pd.read_csv("out/t10_read.csv"); d["day"]="2026-"+d.date.str[5:].str.replace("02-29","02-28"); q=[[a,g.i.astype(int).tolist()] for a,g in d.groupby("day")]
with page("online","jackson","as",today=True) as g:
    o=g.evaluate("""D=>{const C=troutToday.core,X=C.X,o=[];for(const [day,I] of D){C.digest({day,t:0,flow:{},temp:{},now:{},wx:null,err:[]});for(const i of new Set(I)){const R=C.rate(i);if(R)o.push([day,i,R.usT*1.8+32,R.held?1:0,R.tw?1:0,X.el[i]*40,R.sq,R.kind])}}return o}""",q); print(g.err[:2])
d=d.merge(pd.DataFrame(o,columns="day i us held tw el sq kind".split()),on=["day","i"]); d.to_csv("out/t10.csv",index=False); print(len(d))
