"""open rivers drawn by lot to play the closed ones in a rehearsal of the blind test -> rehearsal.csv"""
import sys; sys.path[:0]=["prod"]; import numpy as np,csv,flowlearn as FL; P=FL.Places("prod/places.npz"); r=np.random.default_rng(77); w=csv.writer(open("rehearsal.csv","w")); w.writerow(["map","site"]); days=np.load("/Users/mac/Fishing/local/work.noindex/live-score/flow2/fm/day.npz")["site"]
for m in ("central_vt","lexington_va","jackson"):
    i=np.flatnonzero((P.map==m)&P.gauge&P.full&~P.closed&np.isin(P.site,days)); u=r.permutation(np.unique(P.river[i])); u=u[:max(2,len(u)//4)]
    for a in i[np.isin(P.river[i],u)]: w.writerow([m,P.site[a]])
    print(m,len(u),"rivers",np.isin(P.river[i],u).sum(),"gauges")
