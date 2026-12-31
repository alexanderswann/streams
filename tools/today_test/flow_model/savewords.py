"""the words on big water that a published page says: savewords.py <the page's folder> <output folder of the map it was built from> <out.json>  -> {stretch: [strong, quiet]}, 24 bits each, bit 0 early January. For keepwords.py: made BEFORE a new table or a new build of the map goes in"""
import sys,json,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.realpath(__file__)),os.environ.get("SCRIPTS","../../../scripts"))); os.environ.setdefault("AREA","jackson"); import todaylive as t
dec=lambda s:json.JSONDecoder().raw_decode(s,s.index("{"))[0]
def words(page,R):      # sid -> {code: mask}
    s=open(page).read(); i=s.index("TODAY_BIG"); L=json.JSONDecoder().raw_decode(s,s.index("[",i))[0]; M=dec(open(f"{R}/map3d_data.js").read()); F=[a["properties"] for a in M["streams"]["features"]+((M.get("streams_lake") or {}).get("features") or [])]; sid=t.reach_ids(F,R); o={}
    for m,c,q in L:
        v=0
        for d in q.split(","):
            v+=int(d,36)
            if sid[v]: o.setdefault(sid[v],{}); o[sid[v]][c]=o[sid[v]].get(c,0)|m
    return o
P,R,out=sys.argv[1:4]; a=words(f"{P}/stream_map.html",R); o={}
for s,w in a.items():
    st=w.get(0,0)|w.get(1,0); qu=w.get(6,0)&~st       # (2 to 5, "not known", are the page's own look at the dams: not kept here)
    if st or qu: o[s]=[st,qu]
json.dump(o,open(out,"w"),separators=(",",":")); print(out,len(o),"stretches with words,",sum(1 for v in o.values() if v[0]),"strong")
