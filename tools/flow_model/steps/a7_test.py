"""a7_usgs.py against a made-up server, no request goes out: pages followed and stored, nothing asked twice, half an answer never written, the first busy, a refusal and a foreign host stop it"""
import sys,os,io,re,shutil,runpy,contextlib,time,types,datetime as dt; sys.path.insert(0,"code"); import net,pandas as pd
T="out/a7_test/"; time.sleep=lambda s: naps.append(s); naps=[]; os.environ.update(PACE="0"); log=[]
class R:
    def __init__(s,j,c=200): s.j,s.status_code,s.ok,s.content,s.headers=j,c,c<400,b"x"*100,{"X-RateLimit-Remaining":"900"}
    def json(s): return s.j
H="https://api.waterdata.usgs.gov/ogcapi/v1/collections/"
def server(bad):
    def get(url,params=None,headers=None,timeout=None):
        log.append((url,params)); assert "api_key" not in url.lower() and url.startswith("https://api.waterdata.usgs.gov/"); assert set(headers)<={"User-Agent","X-Api-Key"} and "academic" in headers["User-Agent"]; p=params or {}
        if "time-series-metadata" in url: return R(dict(features=[dict(id=str(i),properties=dict(monitoring_location_id=f"USGS-9900{i:04d}",begin="2000-01-01T00:00:00Z",end="2026-12-01T00:00:00Z"),geometry=dict(coordinates=(-72.,44.))) for i in range(9)],links=[]))
        if "monitoring-locations" in url: return R(dict(features=[dict(id=v,properties=dict(monitoring_location_name="X CREEK",site_type_code="ST",drainage_area=5.)) for v in p["id"].split(",")],links=[]))
        page=int(re.search(r"page=(\d)",url).group(1)) if "page=" in url else 1; ids=(p.get("monitoring_location_id") or "USGS-99000000").split(",")
        if bad=="busy" and page==2: return R({},429)
        if bad=="refused": return R({},403)
        if bad=="half" and page==2: return R({},500)
        return R(dict(features=[dict(properties=dict(monitoring_location_id=v,time=f"2001-01-0{page}",value="3.5",time_series_id="a")) for v in ids[:-1] or ids],links=[dict(rel="next",href=("https://elsewhere.org/" if bad=="host" else H)+"daily/items?page=2")] if page==1 else []))
    return get
def go(bad,fresh=True):
    if fresh: shutil.rmtree(T,ignore_errors=True)
    os.makedirs(T,exist_ok=True); os.environ["A7_DIR"]=T; net.netfetch.get=server(bad); log.clear(); naps.clear(); sys.argv=["a7","central_vt"]; o=io.StringIO(); end=None
    with contextlib.redirect_stdout(o):
        try: runpy.run_path("code/a7_usgs.py",run_name="__main__")
        except SystemExit as e: end=str(e)
    return end,o.getvalue(),len(os.listdir(T+"daily")),len(log)
end,o,n,k=go(None); assert n==9 and end is None,(end,o,n); q=pd.read_csv(T+"daily/99000000.csv.gz"); assert list(q.cfs)==[3.5,3.5]; assert len(pd.read_csv(T+"daily/99000003.csv.gz"))==0; assert min(naps)>=5; print("pages followed, an empty gauge written as empty, 5 s between: ok",k,"requests")
for f in os.listdir(T+"daily"): os.remove(T+"daily/"+f)
end,o,n,k=go(None,False); assert n==9 and k==0; print("a second run asks for nothing: ok")
end,o,n,k=go("half"); assert n==0 and "left for another time" in o; print("half an answer writes nothing: ok")
end,o,n,k=go("busy"); assert "busy 429" in end and n==0; k0=k; end,o,n,k=go(None,False); assert end=="stopped for today" and k==0; print("the first busy ends the day, also for the next start: ok",k0,"requests")
end,o,n,k=go("refused"); assert "refused 403" in end and n==0; print("a refusal stops it: ok")
end,o,n,k=go("host"); assert "another host" in end; print("another host is never asked: ok"); shutil.rmtree(T)
