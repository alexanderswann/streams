"""the maps' daily flows without the gauges still closed for the flow model's blind test: by its one shared list (flow-model/prod/closed.py, read only). Besides, as fixed on Dec 31 before computing: Jackson's
two gauges that its first list (closed_rivers.csv) held and the shared one doesn't: 13015000, on the Gros Ventre as the closed 13014500, and 13018350 (Flat Creek).
flows(map, first day, last day) -> table site_no, date, cfs"""
import sys,pandas as pd
sys.path.insert(0,"/Users/mac/Fishing/local/work.noindex/flow-model/prod"); sys.dont_write_bytecode=True
import closed
W="/Users/mac/Fishing/local/work.noindex/live-score/"; CLOSED=closed.still()|{"13015000","13018350"}
def flows(m,first,last="2026-12-31"):
    q=pd.read_csv(f"/Users/mac/Fishing/data/raw/{m}/_shared/flow/gauges_daily.csv.gz",dtype={"site_no":str}); return q[~q.site_no.isin(CLOSED)&(q.date>=first)&(q.date<=last)&q.cfs.notna()][["site_no","date","cfs"]]
