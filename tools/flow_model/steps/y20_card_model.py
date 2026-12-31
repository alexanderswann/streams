"""the model taught on the card's quantity from the start (y19) against mine translated (x 1.16), without and with the lean; at the maps' places, rivers hidden, the card's reading"""
import sys; exec(open("code/y5_lean.py").read().split('if __name__')[0].replace("G=[(D,S,C,n0) for D in (40,80,200) for S in (.7,1.5,5) for C in (.2,.6,5) for n0 in (1,3,8)]","G=[(80,5,5,1)]")); sys.path[:0]=["prod"]; sys.path[:0]=["code"]; import lean as LN
Y=[]
for t in ("","s11","s12"):
    k=np.full(8328,np.nan)
    for f in range(4): a=np.load(f"out/card/m3{t}_{f}.npz"); k[a["i"]]=a["y"][:,12:20].min(1)
    Y.append(k)
Y=np.mean(Y,0)[q.i.to_numpy(int)]; y=q.y.to_numpy(float); m0=q.mine.to_numpy(float); T=pd.DataFrame(dict(x=x[:,0]*1609.344,y=x[:,1]*1609.344,ln_ka=L,carb=c,group=q.riv))
def leaned(p):
    o=p.copy()
    for m in ms: s=M==m; o[s]+=LN.lean(T[s],T[s],np.clip((y-p)[s],-1.5,1.5),same[np.ix_(s,s)])
    return o
E={"mine x 1.16":m0,"with the lean":leaned(m0),"taught on the card's":Y,"with the lean too":leaned(Y)}; E["both, with the lean"]=(E["with the lean"]+E["with the lean too"])/2
va=M=="lexington_va"; sq=q.sq.to_numpy(float); g=q.g.to_numpy(bool); nt=(c>=.2)&(q.cold.to_numpy(float)==0); EA=q.lon.to_numpy(float)>-100
print(" "*30+" | ".join(E))
for t,s in [("all 14 maps",va|~va),("under 25",sq<25),("Virginia",va),("Virginia under 25",va&(sq<25)),("  its gauges",va&g&(sq<25)),("Virginia limestone",va&(c>=.2)),("  no thermometer",va&nt)]+[(m,M==m) for m in ms]:
    R_={k:riv(np.minimum(abs(y-v),1.5),s) for k,v in E.items()}; b=R_["with the lean"]; j=rng.integers(0,len(b),(1000,len(b))); print(f"{t:26s} {int(s.sum()):4d} | "+" | ".join(f"{v.mean():.3f}" for v in R_.values())+f" | taught+lean over lean {100*np.mean((b-R_['with the lean too'])[j].mean(1)>0):.0f}, both over lean {100*np.mean((b-R_['both, with the lean'])[j].mean(1)>0):.0f} of 100")
