"""the measured places' lows with their river (mean of three splits: m3*.npz) and their 25-mile square (m3sq) hidden, for the cards' step's own test -> prod/hidden_lows.npz"""
import sys; sys.path[:0]=["prod"]; import numpy as np; from lows import as_card; z=np.load("out/p.npz"); n=len(z["site"]); f32="f4"
def rd(t):
    k=np.full(n,np.nan)
    for f in range(4): q=np.load(f"out/m3{t}_{f}.npz"); k[q["i"]]=q["y"][:,12:20].min(1)
    return k
a=np.mean([rd(t) for t in ("","s11","s12")],0); b=rd("sq"); ok=np.isfinite(a)&np.isfinite(b)&(z["map"]!="")&~z["closed"]; np.savez_compressed("prod/hidden_lows.npz",place=np.array([f"{m}:{s}" for m,s in zip(z["map"][ok],z["site"][ok])]),river=(a+as_card(z["lon"]))[ok].astype(f32),square=(b+as_card(z["lon"]))[ok].astype(f32)); print(int(ok.sum()),"places")
