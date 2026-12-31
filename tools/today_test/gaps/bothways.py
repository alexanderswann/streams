"""step 4's pictures: the same card with a dash (as it is) and with a low number and its reason. Nothing of the project changes: the page's text is altered inside the test browser.  bothways.py <map> <scenario> <row> <a|b>"""
import sys, pandas as pd
sys.path.insert(0, "/Users/mac/Fishing/local/work.noindex/live-score-gaps/bin")
from page import *
m, sc, row, way = sys.argv[1:]; i = int(row); f = pd.read_csv(f"{H}/packs/{m}_idx.csv", index_col=0, low_memory=False).loc[i]
SW = [('${high ? "–" : Math.round(R.rating) + "%"}', '${Math.round(R.rating) + "%"}'), ('class="${high ? "qn" : q}"', 'class="${q}"'),
      ('high ? `${high} water by the gauge on this ${water(p)}`', 'high ? "too high to fish"'), ('w.length && !high ? " · " + esc(w.join(", "))', 'w.length || high ? " · " + esc(high ? `${high} water by the gauge on this ${water(p)}` : w.join(", "))'),
      ('${high ? (U =>', '${0 ? (U =>')]
def js(t):
    if way == "a": return t
    for a, b in SW:
        assert t.count(a) == 1, (t.count(a), a); t = t.replace(a, b)
    return t
js(open(f'{H}/online/{m}/stream_map.html').read())
P = "document.querySelector('.maplibregl-popup-content')"
with page("online", m, sc, today=True, js=js) as g:
    g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())"); g.evaluate("([x,y])=>__O.map.jumpTo({center:[x,y],zoom:15})", [f.x, f.y]); quietly(g)
    c = g.evaluate("([x,y])=>{const r=__O.map.getCanvas().getBoundingClientRect(),p=__O.map.project([x,y]);return [r.left+p.x,r.top+p.y]}", [f.x, f.y]); g.touchscreen.tap(*c)
    g.wait_for_function(f"()=>{P}&&{P}.querySelector('.td-box .td-h')"); g.wait_for_timeout(700); g.screenshot(path=f"{H}/shots/both-{m}-{i}-{way}.png")
    print(way, f.n, round(f.a * .386102), g.evaluate(f"{P}.querySelector('.td-h').innerText").replace("\n", " | "), g.err[:3])
