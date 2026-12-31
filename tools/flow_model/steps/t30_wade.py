"""the top for the wading words: the wider of the page's old top and the new one, against the old top alone, with the usual flow each map ships (Vermont the middle of old and new, Jackson and Virginia the old). Danger days found; and false alarms: of the days called dangerous, on how many the real flow lay under the line"""
import sys; src=open("code/t29_danger.py").read().split('rep={}\n')[0].replace("N=np.array(Parallel(3)(delayed(news)(i,use) for i in G))","q9=np.load('out/t29.npz'); assert np.array_equal(q9['G'],G); N=q9['N']").replace("N0=np.array(Parallel(3)(delayed(pg)(i) for i in G))","N0=q9['N0']"); exec(src)
C_=json.load(open("out/verdict.json")); print("verdict",C_)
half=(uO+uK)/2; OT={m:tops(old[m],lime[G],mi[G],W0) for m in old}; NT=tops(base,kn[G],mi[G],W0); GEN=np.maximum.reduce(list(OT.values())); real=Q[G]; L_=lg(line[G])[:,None]; both=np.isfinite(uO[G]).all(1)
care=lg(10.5/30)
def show(t,s0,rows_):
    print("\n"+t+"\n"+f"  {'':44s}"+"".join(f"{a:>34s}" for a in("under 5 sq mi","5 to 15","over 15"))); out={}
    for nm_,fig,top in rows_:
        hit=fig+lg(top)>=L_; hc=fig+lg(top)>=L_+care; l=f"  {nm_:44s}"
        for a,b in((0,5),(5,15),(15,1e9)):
            s=np.flatnonzero(s0&(mi[G]>=a)&(mi[G]<b)); ok=dang[G]&np.isfinite(fig); g=[q for q in s if ok[q].sum()>=3]; h=[100*hit[q][ok[q]].mean() for q in g]; c=[100*hc[q][ok[q]].mean() for q in g]; wet=(W0==2)&np.isfinite(fig)&np.isfinite(real); fa=[100*(real[q]<L_[q])[wet[q]&hit[q]].mean() for q in g if (wet[q]&hit[q]).sum()>=10]; l+=f"{(f'{np.mean(h):.1f} care {np.mean(c):.1f} false {np.mean(fa) if fa else np.nan:.0f} ({len(h)} g)' if h else '-'):>34s}"
        print(l)
for m,fig in (("central_vt",half),("lexington_va",uO),("jackson",uO)):
    s=both&(mp==m); show(m+": its own old tops",s,[("now: old figure, old top",uO[G]+N0,OT[m]),("new figure, new top",fig[G]+N0,NT),("new figure, wider of the two",fig[G]+N0,np.maximum(OT[m],NT))])
show("all gauges, Vermont's rule (middle of old and new usual, Vermont's tops)",both,[("now: old figure, old top",uO[G]+N0,OT["central_vt"]),("new figure, new top",half[G]+N0,NT),("new figure, wider of the two",half[G]+N0,np.maximum(OT["central_vt"],NT))])
show("the 14 maps' other areas: no old table there, the widest of the three",both|(mp!=""),[("new figure, new top",uK[G]+N0,NT),("new figure, general top",uK[G]+N0,np.maximum(GEN,NT))])
