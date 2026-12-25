"""Write the short "start here" page of the fetch desk: ~/fishing-inbox/start-here.html, the downloads the build already has
a reader for (ready.csv), most useful first. A file that has arrived shows as received; a click on Open leaves a mark in the
browser. Usage: python start.py [-o FILE]"""
import os, sys, csv, html
import common as C

PARTS = {"1": ("Fish and waterfalls", "These go into the maps at each map's next rebuild."),
         "2": ("Waterfall lists, one click each", "Each button downloads one state's list by itself. There is no page to look through."),
         "3": ("Where creeks were seen flowing or dry", "Kept beside the maps to check our dry-creek estimates. They don't change a score yet."),
         "4": ("Stream insects", "For the hatch part of the trout calendar.")}
CSS = """body{font:16px/1.45 -apple-system,system-ui,sans-serif;margin:0;background:#f5f6f3;color:#1c2822}main{max-width:760px;margin:0 auto;padding:20px 16px 60px}
h1{font-size:24px;margin:0 0 6px}h2{font-size:18px;margin:30px 0 2px}p{margin:4px 0 10px}.sub{color:#55625a;font-size:14px}ol.how{padding-left:20px;margin:8px 0}
.row{display:flex;gap:14px;align-items:center;background:#fff;border:1px solid #d8dcd5;border-radius:10px;padding:12px 14px;margin:8px 0}.row div{flex:1;min-width:0}.t{font-weight:600}
.pick{font-size:14px;overflow-wrap:anywhere}.m{font-size:13px;color:#55625a}a.b{background:#1f4d3a;color:#fff;text-decoration:none;border-radius:8px;padding:9px 16px;white-space:nowrap}
a.b.seen{background:#dfe6e0;color:#1c2822}a.b:focus-visible{outline:3px solid #7fb69c}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}.grid a.b{text-align:center}.ok{color:#2e7d32;font-weight:600;white-space:nowrap}
@media(prefers-color-scheme:dark){body{background:#141a17;color:#e6ebe7}.row{background:#1d2521;border-color:#344039}.sub,.m{color:#a3b0a8}a.b{background:#2f7d5c}a.b.seen{background:#344039;color:#e6ebe7}.ok{color:#7fce97}}"""


def build(out):
    e, h, rows = html.escape, [], C.ready()
    for p, (title, sub) in PARTS.items():
        rs = [r for r in rows if r["part"] == p]
        h.append(f"<h2>{p}. {e(title)}</h2><p class=sub>{e(sub)}</p>" + ("<div class=grid>" if p == "2" else ""))
        for r in rs:
            ok = C.arrived(r)
            link = "<span class=ok>Received</span>" if ok else f'<a class=b target=_blank rel=noopener href="{e(r["url"])}">{e(r["title"]) if p == "2" else "Open"}</a>'
            if p == "2":
                h.append(link if not ok else f"<span class=ok>{e(r['title'])}: received</span>")
            else:
                h.append(f"<div class=row><div><div class=t>{e(r['title'])}</div><div class=pick>Take {e(r['pick'])}</div>"
                         f"<div class=m>{e(r['what'] + '. ' if r['what'] else '')}Maps: {e(r['maps'])}</div></div>{link}</div>")
        h.append("</div>" if p == "2" else "")
    page = ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Downloads to start with</title><style>" + CSS
            + "</style><main><h1>Downloads to start with</h1><ol class=how><li>Press Open. If the site checks that you are human, pass the check.</li>"
            "<li>Under Attached Files, click the file named here.</li><li>Leave it in Downloads on this Mac. Don't rename or unzip it.</li>"
            "<li>Tell Claude \"done\", after one file or after many.</li></ol>" + "".join(h)
            + "<p class=sub style='margin-top:30px'>The full list is in <a href='fetch-desk.html'>fetch-desk.html</a>.</p></main><script>"
            "var S=JSON.parse(localStorage.getItem('started')||'{}');document.querySelectorAll('a.b').forEach(function(a){if(S[a.href])a.classList.add('seen');"
            "a.addEventListener('click',function(){S[a.href]=1;localStorage.setItem('started',JSON.stringify(S));a.classList.add('seen')})})</script></html>")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    return len(rows), sum(C.arrived(r) for r in rows)


if __name__ == "__main__":
    a = sys.argv[1:]
    o = a[a.index("-o") + 1] if "-o" in a else os.path.join(C.INBOX, "start-here.html")
    print("start page: %d downloads, %d received -> %s" % (*build(o), o))
