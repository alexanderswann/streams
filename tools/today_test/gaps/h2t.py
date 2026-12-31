"""hand-in 1 (site0) against hand-in 2 (site), same flow data, stored readings of Dec 30"""
import pandas as pd, json
for m in ("central_vt","jackson","lexington_va"):
    mi=pd.Series(json.load(open(f"out/mi_{m}.json")))
    for s in ("as","busy"):
        a,b=(pd.read_csv(f"out/s_{k}_{m}_{s}.csv").set_index("i").fillna({"words":"","cfs":-1}) for k in ("site0","site")); b=b.reindex(a.index); M=lambda x:round(float(mi.reindex(a.index)[x].sum()),1); h0,h1=a.held.eq(1),b.held.eq(1); n=~h0&~h1; ln=lambda q:q.w.ge(0)|q.quiet.gt(0)|q.care.gt(0)
        print(f"{m:12s}{s:5s} below dams {M(h0)} -> {M(h1)} mi | not known {M(a.unk.gt(0))} -> {M(b.unk.gt(0))} | number on 'usual' alone {M(h1&b.src.eq('usual')&b.unk.eq(0))} | river's gauge {M(h1&b.src.isin(['river','here']))} | ordinary both times {M(n)}: number changed {M(n&((a.r-b.r).abs()>1e-9))}, cfs changed {M(n&(a.cfs-b.cfs).abs().gt(1e-9))} | red {M(a.w.eq(1))} -> {M(b.w.eq(1))}, lost {M(a.w.eq(1)&~b.w.eq(1))} | any line {M(ln(a))} -> {M(ln(b))}, lost {M(ln(a)&~ln(b))}")
        l=a.w.eq(1)&~b.w.eq(1)
        if l.any(): print("     lost red:",a[l].assign(now=b.src,unk=b.unk,quiet_now=b.quiet,held=b.held).groupby(["src","now","unk","held","quiet_now"]).size().to_dict())
        d=n&((a.r-b.r).abs()>1e-9)
        if d.any(): print("     ordinary changed by, median/most:",(a.r-b.r).abs()[d].median().round(2),(a.r-b.r).abs()[d].max().round(1))
