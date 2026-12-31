"""(w35 with one figure, 1.16, and the range that ships) the usual flow set on the card's low (as the sixth's fill does), or on the card's low brought to my own quantity (the middle flow of the lowest half-month: divided by what lies between the two at the map's other gauges), or left alone: days within 25 and 50 % at hidden gauges, July to October and all year, how the estimate leans, and the range that ships"""
import sys,json; sys.path.insert(0,"code"); AL=sys.argv[1:]==["alone"]; RP=sys.argv[1:]==["repaired"]; sys.argv=["x"]; from e1_daily import *; from joblib import Parallel,delayed; import glob
w=np.load("out/w32b.npz"); rat=np.full(n,np.nan); rat[w["g"]]=w["d"]; card=np.full(n,np.nan); mpz=z["map"].astype(str)
for f in glob.glob("out/w33alone_*.npz" if AL else "out/w33g_*.npz" if RP else "out/w33_*.npz"): q=np.load(f); card[q["i"]]=q["card"]
card=card+la; m3=np.load("out/m3.npz"); new=m3["K_new"]+la[:,None]; old=load(["old"])["old"]+la[:,None]; USE={"central_vt":.5,"lexington_va":1.,"jackson":1.}; K=np.where(np.array([USE.get(m,0) for m in mpz])[:,None]>0,old*np.array([USE.get(m,0) for m in mpz])[:,None]+new*(1-np.array([USE.get(m,0) for m in mpz])[:,None]),m3["K"]+la[:,None])
rr=np.full(n,np.nan)      # ln ratio, by the map's other rivers, drawn to the country's
for i in rows:
    k=(mpz==mpz[i])&np.isfinite(rat)&(r!=r[i]); rr[i]=np.log(1.16) if z['lon'][i]>-100 else 0.
def on(L): ml=K[:,12:20].min(1); return np.log(np.maximum(np.exp(K)+(np.exp(L)-np.exp(ml))[:,None],np.exp(L)[:,None]))
S={"alone":K,"on the card":on(card),"on the card, my quantity":on(card-rr),"half":on((card-rr+K[:,12:20].min(1))/2),"quarter":on(.25*(card-rr)+.75*K[:,12:20].min(1))}; idx=np.flatnonzero(opn&(mpz[rows]!="")&np.isfinite(card[rows])&np.isfinite(K[rows]).all(1)&(np.isfinite(Q).sum(1)>300)); use=live&opn; N=np.array(Parallel(4)(delayed(news)(i,use) for i in idx)); O=Q[idx]; J=SEA["Jul-Oct"]; rng=np.random.default_rng(0); print(len(idx),"gauges")
res={k:(lambda E:(right(E,O,.25),right(E,O,.5),E-O))(onday(v[rows[idx]])+N) for k,v in S.items()}
def line(t,s):
    if s.sum()<3: return
    u,ix=np.unique(r[rows[idx]][s],return_inverse=True); o=[]; B={}
    for k,(a,b,e) in res.items():
        x,y=100*np.nanmean(a[s][:,J],1),100*np.nanmean(b[s][:,J],1); ya=100*np.nanmean(b[s],1); l=np.nanmedian(e[s][:,J],1); B[k]=y; o.append(f"{k}: {x.mean():.0f}/{y.mean():.0f}, year {ya.mean():.0f}, leans x{np.exp(np.mean(np.clip(l,-1.5,1.5))):.2f}, miss of the middle {np.mean(np.minimum(abs(l),1.5)):.3f}")
    A_=np.array([np.bincount(ix,B["half"]-B[k])/np.bincount(ix) for k in ("alone","on the card, my quantity")]); jj=rng.integers(0,len(u),(2000,len(u))); o.append("half better than alone in %.0f, than my quantity in %.0f"%tuple(100*np.mean(a_[jj].mean(1)>0) for a_ in A_))
    d=B["on the card, my quantity"]-B["on the card"]; c=np.bincount(ix); dr=np.bincount(ix,d)/c; j=rng.integers(0,len(u),(2000,len(u))); print(f"{t:14s} {s.sum():3d} | "+" | ".join(o)+f" | better so in {100*np.mean(dr[j].mean(1)>0):.0f} of 100")
mp=mpz[rows[idx]]; mi=z["km2"][rows[idx]]/2.59; NT="/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/flow-model/maps/rehearsal-dec31"; SPQ=m3["Q"]; carb=np.nan_to_num(np.load("prod/places.npz")["carb"]) 
was=np.load("out/p.npz")["closed0"][rows[idx]]
for m in ("central_vt","lexington_va"):
    for t_,s in (("the gauges of the blind test of Dec 30",(mp==m)&was),("the other open gauges",(mp==m)&~was)):
        if s.any(): print(m,t_,int(s.sum()),"| days July-October within 25/50 %: "+" | ".join(f"{k} {100*np.nanmean(np.nanmean(a[s][:,J],1)):.0f}/{100*np.nanmean(np.nanmean(b[s][:,J],1)):.0f}" for k,(a,b,e) in res.items()))
if RP:      # what known6.py writes into the sixth's files: the table as it ships, set on the card's low (the card's step with the repaired gauges, whole river hidden)
    nm={"card":"on the card","own":"on the card, my quantity","middle":"half"}; json.dump({m:{k:dict(gauges=int((mp==m).sum()),within50=int(round(100*np.nanmean(np.nanmean(res[v][1][mp==m][:,J],1)))),within25=int(round(100*np.nanmean(np.nanmean(res[v][0][mp==m][:,J],1))))) for k,v in nm.items()} for m in ("central_vt","lexington_va")},open("out/shipped.json","w"),indent=1); print(open("out/shipped.json").read())
