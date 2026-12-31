import pandas as pd, json
for m in ("central_vt","jackson","lexington_va"):
    mi=pd.Series(json.load(open(f"out/mi_{m}.json")))
    for s in ("as","busy"):
        a,b=(pd.read_csv(f"out/s_{k}_{m}_{s}.csv").set_index("i").fillna({"words":""}) for k in ("site0","site")); n=a.held.eq(0); M=lambda x:round(float(mi.reindex(a.index)[x].sum()),1); wa,wb=a.w.ge(0)|a.quiet.gt(0)|a.care.gt(0),b.w.ge(0)|b.quiet.gt(0)|b.care.gt(0)
        print(f"{m:13s}{s:5s} below dams {M(~n)} mi, on 'usual' alone {M(~n&a.src.eq('usual'))}: with a number before {M(~n&a.src.eq('usual'))}, after {M(~n&b.src.eq('usual')&b.unk.eq(0))} | ordinary: estimate before {M(n&a.src.isin(['near','here']))}, after {M(n&b.src.isin(['near','here'])&b.unk.eq(0))}; numbers changed on {M(n&((a.r-b.r).abs()>1e-9))} mi | red wading line before {M(a.w.eq(1))}, after {M(b.w.eq(1))}; any wading line {M(wa)}, {M(wb)}")
