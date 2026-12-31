"""the wading figure of a flow table's worked examples against the page's own tops: wadepar.py <site> <map> <parity json>"""
import sys; sys.path.insert(0,"bin"); from page import *; import math
st,m,p=sys.argv[1:4]; J=json.load(open(p)); F=json.load(open(f"out/sid_{m}.json")); at={s:i for i,s in enumerate(F) if s}
rows=[[at[r[0]],int(d["day"][5:7]),r] for d in J if len(d["live"])>=3 for r in d["rows"] if r[4]=="estimated" and r[0] in at and r[1] is not None and r[8] is not None]; print(len(F),"stretches |",sum(len(d["rows"]) for d in J),"examples,",len(rows),"with a figure |",rows[0])
JS="""rows=>{const X=troutToday.core.X,W=X.fl.wade;return rows.map(([i,mo,r])=>{const sq=(X.D.sq||{})[i]||10**(X.la[i]*.08-2)*.386102,z=X.fl.sq_mi.filter(v=>sq>=v).length,h=mo>=7&&mo<=10?1:0,k=Math.log(r[5]),w=k<-.25?0:k>.25?2:1;return [X.fl.range[X.qk[i]][z][h][w][1],W.top[X.qc[i]][(W.sq_mi||X.fl.sq_mi).filter(v=>sq>=v).length][h][w],sq,w]})}"""
with page(st,m,"as",today=True) as g: T=g.evaluate(JS,rows)
bad=[(r[2][0],r[2][8],round(r[2][1]*max(t[0],t[1]),2),t,r[2][3]) for r,t in zip(rows,T) if abs(r[2][1]*max(t[0],t[1])/r[2][8]-1)>.01]
print("same within 1 %:",len(rows)-len(bad),"of",len(rows),"| the old top is the wider on",sum(t[1]>t[0] for t in T),"| not:",bad[:6])
