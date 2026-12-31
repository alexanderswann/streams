"""the project's own fetcher, for the scripts here"""
import os, sys
sys.dont_write_bytecode = True
os.environ.setdefault("AREA", "central_vt")
sys.path.insert(0, "/Users/mac/Fishing/.claude/worktrees/flow-model-c4524d/scripts")
os.environ.setdefault("ROBOTS_DIR", "/Users/mac/Fishing/local/work.noindex/flow-model/raw/robots")
import netfetch
UA = {"User-Agent": "stream-map-research/0.1 (automated reader; academic)"}
def get(url, **kw):
    kw.setdefault("timeout", 120); kw.setdefault("tries", 2)
    return netfetch.fetch("GET", url, headers=UA, **kw)
def save(url, path, **kw):
    if os.path.exists(path): return path
    r = get(url, **kw); open(path + ".tmp", "wb").write(r.content); os.replace(path + ".tmp", path); return path
