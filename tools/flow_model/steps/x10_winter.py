"""Jackson's three fills side by side: A the same cfs off all year, B the winter kept on big rivers (Dec 31, 2 pm, given up), C the season rule (season.py). 1 what the page itself says with each (todaylive.big_water: its fixed words of big water and its quiet lines, by half-month; on a map without figures in cfs it uses the table for nothing else), against what it says now; 2 the same as if it did show cfs: warned with the neighbours at 1.5, 2, 3 times the usual, on the river stretches that lose water; 3 what moves elsewhere. OLDBUILD as m41"""
import sys,io,contextlib,os; sys.argv=["x","jackson","theirs/scripts","out/six/sixth/jackson/built"]; os.environ.setdefault("OLDBUILD","raw/before6/jackson/page")
with contextlib.redirect_stdout(io.StringIO()): exec(open("code/m41_page_words.py").read().split('S,Q=strong(sys.argv[4]')[0])
import gzip,base64; sys.path[:0]=["code","prod6"]; import season,stretches; T={k:f"out/six/{v}/jackson/table" for k,v in (("A","sixth-A"),("B","sixth-B"),("C","sixth")) if os.path.exists(f"out/six/{v}/jackson/table")}; T["page"]="out/six/sixth-A/jackson/before"
def rd(f): j=json.load(open(f"{f}/jackson_flow.json")); d=pd.read_csv(io.BytesIO(gzip.decompress(base64.b64decode(open(f"{f}/jackson_flow.csv.gz.b64").read()))),dtype={"g":str}).drop_duplicates("sid").set_index("sid").reindex(sid); return np.exp((d.l.fillna(0).values[:,None]+np.array(j["shapes"],float)[d.s.fillna(0).astype(int).values])/100)
U={k:rd(f) for k,f in T.items()}; bits=lambda v:np.array([[int(x)>>h&1 for h in range(24)] for x in v],bool); inn=np.isin(np.arange(24),season.TAKEN); W0=bits(old); Q0=bits(oq); s=stretches.table("out/six/sixth/jackson/built").set_index("sid").reindex(sid).reset_index() if False else stretches.table("out/six/sixth/jackson/built"); assert (s.sid.values==sid).all(); ls=season.loses(s); nm=b["name"].fillna("unnamed").values; M=mi[:,None]
print("1. the page's own words, mile-half-months"); print(f"   now: big water {(M*W0).sum():.0f}, on the stretches that lose water {(M*W0)[ls].sum():.0f}")
for k in [x for x in T if x!="page"]:
    S,Q=strong(T[k]); S,Q=bits(S),bits(Q); L=W0&~S; both=L&~Q; f=lambda X:f"{(M*X)[:,inn].sum():.1f} early July to early October, {(M*X)[:,~inn].sum():.1f} otherwise"; print(f"   {k}: big water lost {(M*L).sum():.1f} ({f(L)}) | with no quiet line left there either: {(M*both).sum():.1f} ({f(both)}) | on stretches that lose water: {(M*L)[ls].sum():.1f}, Gros Ventre {(M*L)[nm=='Gros Ventre River'].sum():.1f} ({(M*L)[nm=='Gros Ventre River'][:,~inn].sum():.1f} outside) | new {(M*(S&~W0)).sum():.0f}")
sq=b.area_full_km2.values/2.59; line=(30*np.maximum(sq,.01)**.37)[:,None]; gv=(nm=="Gros Ventre River")&ls
print("2. if it showed cfs: warned with the page's flow and not with this one, mile-half-months")
for n_,g in (("Gros Ventre",gv),("all that lose water",ls)):
    for x in (1.5,2,3):
        o_=U["page"]*x>=line; print(f"   {n_}, neighbours at {x} times: of {(M*o_)[g].sum():.0f}: "+" | ".join(f"{k} {(M*(o_&~(U[k]*x>=line)))[g].sum():.0f} ({(M*(o_&~(U[k]*x>=line)))[g][:,inn].sum():.0f} in the season, {(M*(o_&~(U[k]*x>=line)))[g][:,~inn].sum():.0f} outside)" for k in U if k!="page"))
print("3. elsewhere, against A")
for k in [x for x in U if x not in("page","A")]: e=np.abs(np.log(U[k]/U["A"])).max(1); print(f"   {k}: over 10 % in some half-month on {mi[~ls&(e>.095)].sum():.1f} mi, over 25 % on {mi[~ls&(e>.223)].sum():.1f} mi; on stretches that lose water {mi[ls&(e>.095)].sum():.1f} mi")
low=s.low_cfs.values.astype(float); ok=np.isfinite(low)&(low>.05)
for k in U: f=np.abs(np.log(U[k][:,12:20].min(1)/low)); print(f"   {k}: late-summer flow over 1.5 times off the card on {(ok&(f>.405)).sum()} stretches, {mi[ok&(f>.405)].sum():.2f} mi",end=";")
W=[0,4,6,8,10,11,12,14,17,18,19,21]; N="Jan Mar1 Apr1 May1 Jun1 Jun2 Jul1 Aug1 Sep2 Oct1 Oct2 Nov2".split(); print("\n4. the year on the rivers, cfs\n"+" "*28+" ".join(x.rjust(5) for x in N))
for n_ in ("Gros Ventre River","Cottonwood Creek","Lake Creek","Flat Creek","Pacific Creek"):
    g=ls&(nm==n_)&(sq>5)
    if n_=="Gros Ventre River": g&=U["A"][:,0]<.5*U["page"][:,0]
    for k in U: print(f"{n_[:17]:18s} {mi[g].sum():4.1f} {k:4s}"," ".join(f"{np.average(U[k][g][:,h],weights=mi[g]):5.0f}" for h in W)) if g.any() else None
