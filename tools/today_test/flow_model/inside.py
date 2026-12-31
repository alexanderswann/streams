"""rngmap.py's ranges at a map's own hidden gauges, one by one: the share of days inside, July-October and the other months, with the gauge's river left out of the range too; and the number for the other months"""
import sys; MAP=sys.argv[1]; sys.argv=["rngmap.py",MAP,"1.0"]; exec(open("rngmap.py").read().split('T_,v=stretch(D); print("stretch",v)')[0])
nm=dict(zip("g"+g.index.astype(str),g.station_nm)); q=D[D.lex&(D.src=="gauge")].copy(); q["w50"]=abs(np.expm1(-q.e))<=.5; q["above"]=0; t=q.groupby(["id","su"]).agg(mi=("mi","first"),k=("k","first"),inside=("in","mean"),w50=("w50","mean")).unstack("su"); t.index=[nm[i][:36] for i in t.index]; print((t*1).round(2).sort_values(("mi",0)).to_string())
print("OTHER MONTHS (Nov-Jun): within 50 % on",round(100*q[q.su==0].groupby("id").w50.mean().mean(),1),"of 100 days; July-October",round(100*q[q.su==1].groupby("id").w50.mean().mean(),1))
a=q[q.su==0]; al=[]
for i in np.flatnonzero(E_&(g["map"]==MAP).values): k=np.flatnonzero((su==0)&np.isfinite(err[i])); al.append((abs(np.expm1(-err[i,k]))<=.5).mean())
print("other months, all days:",round(100*np.mean(al),1),"gauges",len(al))
