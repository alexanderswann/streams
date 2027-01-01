"""the page's own file of today (today_data.js) from a finished build and the flow table handed over, into this folder alone: what the page will say of it. argv: map, build folder (test6-...), folder with data/ and page/"""
import sys,os; m,T,D=sys.argv[1:4]; os.environ["AREA"]=m; sys.path.insert(0,f"{T}/scripts"); import todaylive as tl
import glob; sh=[p for p in (f"{T}/data/raw/{m}/_shared",) if os.path.isdir(p+"/flow")][0]; print("shared",os.path.realpath(sh)); print(tl.write(f"{T}/output/{m}",sh,f"{D}/data/{m}.json",out=f"{D}/page"))
