"""a second learner of our own in place of the old model: m26's forests by their mean, with the gauges' and the hand places' leftover, a third beside the repaired one"""
import re; s=open("code/m46_mix.py").read(); a='b=op&np.isfinite(low)'; i=s.index("for t in have_:\n    for q_ in"); j=s.index(a)
add='''O6=np.load("out/v6/places.npz"); key=lambda q:[f"{a}|{b if not c else ''}|{c}" for a,b,c in zip(q["site"],q["map"],q["gauge"])]; at={k:i for i,k in enumerate(key(z))}; to=np.array([at.get(k,-1) for k in key(O6)]); M={}
for t2 in ("base","xown"):
    for s in seeds:
        fs=glob.glob(f"out/m26{t2}s{s}_[0-3].npz")
        if len(fs)<4: continue
        y=np.full((n,24,2,3),np.nan)
        for f_ in fs: q=np.load(f_); y[to[q["i"]]]=q["y"]
        M[t2,s]=y
print("second learners",{k:v.shape for k,v in M.items()})
dk=(1-carb)[:,None]
for t in ("base",):
    F1=lambda s,t=t:bl(Y[t,s][0]["repaired"],Y["base",s][1]); V["repaired, old a third"]=lambda s:(2*F1(s)+old)/3
    for t2 in ("base",):
        if not all((t2,s) in M for s in seeds): continue
        for n_,g_ in (("mean, no leftover",lambda y:y[:,:,1,0]),("mean, gauges' leftover",lambda y:y[:,:,1,1]),("mean, hand places' too",lambda y:y[:,:,1,2]),("mean, theirs, fading",lambda y:y[:,:,1,0]+(y[:,:,1,2]-y[:,:,1,0])*dk),("middle, hand places' too",lambda y:y[:,:,0,2])):
            V[f"{t2} {n_} alone"]=lambda s,g_=g_,t2=t2:bl(g_(M[t2,s]),Y["base",s][1]); V[f"repaired + third {n_}"]=lambda s,g_=g_,t2=t2:(2*F1(s)+g_(M[t2,s]))/3
        V["repaired + third mean, theirs, + old"]=lambda s:(2*F1(s)+M["base",s][:,:,1,2]+old)/4
'''
s=s[:i]+add+s[j:]; s=s.replace("import os,sys,types;","import os,sys,types,glob;").replace('for t in ("base","own"):\n    for s in seeds','for t in ("base",):\n    for s in seeds').replace('have_=[t for t in ("base","own")','have_=[t for t in ("base",)'); open("code/m47_run.py","w").write(s)
