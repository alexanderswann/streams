"""the page's own request, once, for real: all listed gauges in one. Does it answer, how fast, which are missing or old, may a web page read it?"""
import csv,json,subprocess,datetime as dt,time
from urllib.parse import urlencode
L=[r for r in csv.DictReader(open("code_corps/data/today/corps_gauges.csv")) if r["office"]=="NAO"]; n=len(open("corps/requests.log").read().splitlines()); assert n<20
U="https://cwms-data.usace.army.mil/cwms-data/timeseries/recent?"+urlencode({"office":"NAO","ts-ids":",".join(r["series"] for r in L),"unit-system":"EN"}); print("gauges",len(L),"address",len(U),"characters")
open("corps/requests.log","a").write(f"{dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))):%m-%d %H:%M} {n+1} timeseries/recent, office NAO, 20 gauges\n")
r=subprocess.run(["curl","-s","-m","40","-A","stream-map-research/0.1 (automated reader; academic)","-H","Origin: https://example.org","-D","corps/h4.txt","-o","corps/recent.json","-w","%{http_code} %{size_download} bytes %{time_total} s",U],capture_output=True,text=True).stdout; print(r)
h=open("corps/h4.txt").read().lower(); print([l for l in h.splitlines() if "allow-origin" in l or "retry" in l or "content-type:" in l])
if r[:3]!="200": raise SystemExit("no answer to use")
of={r["series"]:r for r in L}; now=time.time(); got={}
for x in json.load(open("corps/recent.json")):
    q=x["dqu"]; got[x["id"]]=q
for r_ in L:
    q=got.get(r_["series"]); print(r_["site"],r_["office"],"-" if not q else (q["unit-id"],q.get("value") and round(q["value"],1),"quality",q.get("quality-code"),f"{(now-q['date-time']/1000)/3600:.1f} h old"))
print("answered",len(got),"unknown names",[k for k in got if k not in of][:3])
