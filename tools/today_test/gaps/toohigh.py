"""pictures only: a river below a dam that its gauge says is too high, on the map: as now (thin gray), red, red with white dashes.  toohigh.py <now|red|dash> <lat,lon,zoom>"""
import sys; sys.path.insert(0,"bin"); from page import *
v,at=sys.argv[1:3]; y,x,z=map(float,at.split(","))
def js(t):
    if v=="now": return t
    R=[('      const u = usualRate(i, h), v = Math.round(R.rating * 10) / 10;\n','      { const V = riverOf(R), G = V && !V.warn ? V.R : R.mine && R.held ? R : null; if (G && G.hi < 0.92) { map.setFeatureState({source: "streams", id: i}, {td: -2, tr: -2}); continue; } }\n      const u = usualRate(i, h), v = Math.round(R.rating * 10) / 10;\n'),
       ('["case", ["==", ["feature-state", "td"], -1], -1,','["case", ["==", ["feature-state", "td"], -2], 60, ["==", ["feature-state", "td"], -1], -1,'),
       ('cm: calH === "t" ? ["case", noneV(), NONECOL,','cm: calH === "t" ? ["case", ["==", ["feature-state", "td"], -2], "#c92a2a", noneV(), NONECOL,'),
       (' Gray = under 15${shut',' <div class="td-kn"><i style="background:%s"></i><span>Too high today, by the gauge on the river.</span></div> Gray = under 15${shut' % ("#c92a2a" if v=="red" else "repeating-linear-gradient(90deg,#c92a2a 0 6px,#fff 6px 9px)"))]
    if v=="dash": R+=[('"line-opacity", cal && calH === "t" ? ["case", noneV(),','"line-opacity", cal && calH === "t" ? ["case", ["==", ["feature-state", "td"], -2], 0.95, noneV(),'),('"line-dasharray": [0.01, 2.6], "line-opacity": 0','"line-dasharray": [0.9, 1.8], "line-opacity": 0'),('"line-cap": "round"},\n      paint: {"line-color": "#ffffff", "line-width": ["interpolate", ["linear"], ["zoom"], 7, 1, 10, 1.6, 13, 2.6]','"line-cap": "butt"},\n      paint: {"line-color": "#ffffff", "line-width": ["interpolate", ["linear"], ["zoom"], 7, 1.4, 10, 2.6, 13, 4]')]
    for a,b in R: assert t.count(a)==1,(t.count(a),a[:80]); t=t.replace(a,b)
    return t
with page("site","lexington_va","as",today=True,js=js) as g:
    g.evaluate("[...document.querySelectorAll('button,a')].filter(e=>e.innerText.trim()==='Got it').forEach(e=>e.click())"); g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[x,y,z]); quietly(g,8000); g.screenshot(path=f"shots/th-{v}.png")
    if v!="now": g.get_by_text("Colours, legend",exact=False).first.click(); g.wait_for_timeout(900); g.screenshot(path=f"shots/th-{v}-key.png")
    print(v,[e for e in g.err if "404" not in e][:3])
