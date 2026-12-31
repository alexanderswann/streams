"""what the cards' own test says to three quarters or all of my figure: typical error, rms, and how sure the gain is, by river and by square, each map that takes it. argv: maps"""
import sys; src=open("code/h13_gate.py").read(); i=src.index("on,rows=H.gate_learned"); head=src[:i]; tail='''
    f=u; e=(f.est-f.ours).to_numpy(float); free=f.free.to_numpy(bool)&~(f.kind.eq("state")&f.learned.isna()).to_numpy(bool); river=f.path.where(f.path.notna(),-1.0-np.arange(len(f))).to_numpy(); square=(f.x.floordiv(H.SQUARE_M)*1e5+f.y.floordiv(H.SQUARE_M)).to_numpy(); o=[]
    for by,g in (("river",river),("square",square)):
        c=H.hidden(f,"path" if by=="river" else "square",trend=True,line=False,keep=H.standing(f)) if g0["trend"] else np.zeros(len(f)); c=np.clip(c,-H.MOST,H.MOST); t=f.assign(learned=f.learned_sq) if by=="square" else f; E={0:(e-c)[free]}; E.update({s:(e-H.with_learned(t,c,s))[free] for s in (1.,1.5,2.)}); fac=pd.factorize(g[free])[0]
        def sure(a,b,rms=True): d=(np.clip(a,-2.5,2.5)**2-np.clip(b,-2.5,2.5)**2) if rms else np.minimum(abs(a),1.5)-np.minimum(abs(b),1.5); d=np.bincount(fac,d); k=np.random.default_rng(0).integers(0,len(d),(2000,len(d))); return 100*np.mean(d[k].sum(1)>0)
        o.append(f"{by}: "+" | ".join(f"{s/2:.2f} x{H.errors(v)[0]:.3f} rms {H.errors(v)[2]:.3f} mean {np.mean(np.minimum(abs(v),1.5)):.3f}"+(f" sure {sure(E[s-.5 if s>1 else 0],v):.0f} (mean {sure(E[s-.5 if s>1 else 0],v,False):.0f})" if s else "") for s,v in E.items()))
    print(m,"\\n   ".join([""]+o),flush=True)
'''; exec(head+tail)
