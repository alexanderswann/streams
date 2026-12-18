"""(tools/worker/receive_map.sh runs it.) Give a received map's files back the exact modification times its build record names (rsync to the Mac keeps whole
seconds only): for each file a recorded run wrote, when the file's size matches and its time is that same second."""
import json, os, sys
root, area = sys.argv[1], sys.argv[2]
out = f"{root}/output/{area}"
d = json.load(open(f"{out}/build_stamp.json"))
want = {}
for r in d["runs"].values():
    for f, (mt, sz) in r.get("wrote", {}).items():
        if r.get("ended", 0) >= want.get(f, (0, 0, 0))[2]:
            want[f] = (mt, sz, r.get("ended", 0))
fixed = same = skip = 0
for f, (mt, sz, _) in want.items():
    p = f"{out}/{f}"
    if not os.path.exists(p):
        continue
    st = os.stat(p)
    if st.st_mtime_ns == mt:
        same += 1
    elif st.st_size == sz and st.st_mtime_ns // 10**9 == mt // 10**9:
        os.utime(p, ns=(st.st_atime_ns, mt)); fixed += 1
    else:
        skip += 1; print("left as is:", f, st.st_size, sz, st.st_mtime_ns, mt)
print(f"{area}: {fixed} build times restored, {same} already exact, {skip} left as is (the gate will name those)")
