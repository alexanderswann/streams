"""how many live gauges each map lists, within 150 miles, before and now; and how many carry any weight on it"""
import sys,csv,glob,json; sys.path[:0]=["prod"]; import numpy as np,flowlearn as FL; P=FL.Places("prod/places.npz"); BX={q["map"]:[float(q[c]) for c in "wsen"] for q in csv.DictReader(open("raw/boxes.csv"))}; was={}
for f in glob.glob(sys.argv[1]+"/maps*/*_flow.json"): was[f.split("/")[-1][:-10]]=len(json.load(open(f))["gauges"])
for m,(w,s,e,n) in BX.items():
    d=np.hypot(*(P.xy-FL.plane(np.clip(P.lat,s,n),np.clip(P.lon,w,e))).T); k=P.full&P.live&~P.closed; print(f"{m:14s} listed before {was.get(m)} | now within 150 mi {(k&(d<=150)).sum()}, 100 mi {(k&(d<=100)).sum()}, 60 mi {(k&(d<=60)).sum()}, on the map {(k&(d<=0)).sum()}")
