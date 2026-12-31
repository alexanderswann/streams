"""LN.lean() against the test's own sums (y5_lean.py), and how it does when a map hears its own places only"""
import sys; exec(open("code/y5_lean.py").read().split('if __name__')[0].replace("G=[(D,S,C,n0) for D in (40,80,200) for S in (.7,1.5,5) for C in (.2,.6,5) for n0 in (1,3,8)]","G=[(80,5,5,1)]")); sys.path[:0]=["prod"]; sys.path[:0]=["code"]; import lean as LN
t=pd.DataFrame(dict(x=x[:,0]*1609.344,y=x[:,1]*1609.344,ln_ka=L,carb=c,group=q.riv)); a=LN.lean(t,t,e,same); print("most apart from the test's sums:",float(np.max(abs(a-R[(80,5,5,1)]))))
b=np.zeros(n)
for m in ms: k=M==m; b[k]=LN.lean(t[k],t[k],e[k],same[np.ix_(k,k)])
va=M=="lexington_va"; sq=q.sq.to_numpy(float); g=q.g.to_numpy(bool); nt=(c>=.2)&(q.cold.to_numpy(float)==0); f=lambda p,s:riv(np.minimum(abs(e-p),1.5),s).mean()
for t_,s in (("all maps",va|~va),("Virginia",va),("Virginia under 25",va&(sq<25)),("its gauges",va&g&(sq<25)),("limestone, no thermometer",va&nt)): print(f"{t_:26s} as it was {f(0,s):.3f} | all maps' places {f(a,s):.3f} | the map's own alone {f(b,s):.3f}")
for m in ms: print(m,round(f(0,M==m),3),round(f(a,M==m),3),round(f(b,M==m),3),end=" | ")
