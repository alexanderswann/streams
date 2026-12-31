import os,sys,json,numpy as np
m=sys.argv[1]; H="/Users/mac/Fishing/local/work.noindex/live-score-gaps"; sys.path.insert(0,f"{H}/root_{m}/scripts")
import tiles
from shapely.geometry import shape
s=open(f"{H}/root_{m}/output/{m}/today_data.js").read(); D=json.JSONDecoder().raw_decode(s,s.index("{"))[0]
s=open(f"{H}/root_{m}/output/{m}/map3d_data.js").read(); G=json.JSONDecoder().raw_decode(s,s.index("{"))[0]["streams"]["features"]
K={i:k for k,q in D["lo"]["v"] for i in q}; I=sorted(K); mz=[tiles.stream_minzoom(G[i]["properties"]) for i in I]; geo=np.array([shape(G[i]["geometry"]) for i in I],dtype=object)
z0=tiles.small_from(geo,[G[i]["properties"].get("o") for i in I],5)
json.dump([[i,K[i],int(a),int(b),G[i]["properties"]["y"],G[i]["properties"]["x"],tiles.miles(G[i]["geometry"]),G[i]["properties"].get("fs") or 0] for i,a,b in zip(I,mz,z0)],open(f"{H}/out/loexp_{m}.json","w")); print(m,len(I))
