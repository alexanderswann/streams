import pandas as pd, numpy as np, glob, sys
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
fs = sorted(glob.glob('census/*_detail.csv'))
t = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
t = t[t.in_map]
s = t[(t.dep_km2 >= 1) & (t.maxoff_m >= 150)].copy()
def cls(r):
    rim, rl = r.rim_m, r.rim_len_m
    if pd.notna(rim) and rim >= 1:
        if rl <= 100 + 5 * rim:
            return 'barrier, road' if r.road else 'barrier, no road'
        return 'line over high ground'
    if pd.notna(rim) and rim > 0:
        return 'low rim (<1 m)'
    if pd.isna(rim):
        return 'no NHD line below'
    return 'ground falls away'
s['cause'] = s.apply(cls, axis=1)
s = s.sort_values('dep_km2', ascending=False).drop_duplicates(['area', 'back_x', 'back_y'])
s['kmbin'] = pd.cut(s.dep_km2, [1, 10, 100, 1e6], labels=['1-10', '10-100', '100+'])
print('departures (1+ km2 diverted, 150+ m off NHD), one per place where the water comes back:', len(s))
print(pd.crosstab(s.area, s.cause, margins=True))
print(pd.crosstab(s.cause, s.kmbin, margins=True))
g = s.groupby('cause').agg(n=('line', 'size'), drawn_off_mi=('drawn_off_m', lambda x: x.sum() / 1609.34),
                             undrawn_mi=('undrawn_m', lambda x: x.sum() / 1609.34), named=('name', lambda x: x.notna().sum()))
print(g.round(1))
s.to_csv('census/significant.csv', index=False)
if len(sys.argv) > 1:
    print(s[s.cause.str.startswith(sys.argv[1])].sort_values('dep_km2', ascending=False)[['area', 'name', 'dep_km2', 'maxoff_m', 'off_m', 'bypass_m', 'drawn_off_m', 'undrawn_m', 'rim_m', 'rim_len_m', 'road', 'fill_dep', 'lat', 'lon']].head(40).to_string())
