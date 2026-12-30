"""which answers of the spring map change with the new cards' low flow (only the share of the late-summer flow the measured springs give moves)"""
import sys,os; sys.path.insert(0,os.getcwd()); import build3 as B,pandas as pd,numpy as np,shutil
SP="/private/tmp/claude-501/s/802880871435/scratchpad/"; m="lexington_va"; rc=B.pd.DataFrame.to_csv; out={}
def grab(self,p,*a,**k): out[os.path.basename(str(p))]=self.copy()
B.pd.DataFrame.to_csv=grab
r=lambda p:pd.read_csv(p,low_memory=False).drop_duplicates("sid").set_index("sid"); L,N=r(SP+"rootL/output/lexington_va/stream_reaches_ranked.csv"),r(SP+"rootN/output/lexington_va/stream_reaches_ranked.csv")
B.X0=B.X0[B.X0["map"]==m].reset_index(drop=True); lo=B.X0.lowc.copy(); print("lowc against the test site's card low: the same within 2 % on",round(float((abs(lo/L.low_cfs.reindex(B.X0.sid).values-1)<.02).mean()),3))
B.build(m); a=out[f"n_{m}.csv"].set_index("sid"); a_=out[f"np_{m}.csv"].set_index(["sid","k"]); n=N.low_cfs.reindex(B.X0.sid).values; B.X0["lowc"]=np.where(np.isfinite(n),n,lo); B.X0["wshare"]=B.X0.wshare*(lo.clip(lower=.01)/B.X0.lowc.clip(lower=.01)); B.build(m); b=out[f"n_{m}.csv"].set_index("sid")
b_=out[f"np_{m}.csv"].set_index(["sid","k"]).reindex(a_.index); st=(a_.answer.fillna("")!=b_.answer.fillna(""))|(a_.why.fillna("")!=b_.why.fillna("")); really=a.index.isin(a_.index[st.values].get_level_values(0))      # (a stretch half one answer, half the other takes either: only where a step of it changed)
c=really&((a.answer!=b.answer)|(a.why.fillna("")!=b.why.fillna(""))); print("stretches whose answer or reason changes",int(c.sum()),round(float(b.mi[c].sum()),1),"mi"); print(pd.crosstab([a.answer[c],a.why[c].astype(str).str[:60]],[b.answer[c]]).to_string()); rc(b[c].assign(answer0=a.answer[c],why0=a.why[c]),SP+"sm12/changed.csv")
