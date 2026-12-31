import sys; sys.path.insert(0,"bin"); from page import *
with page("site","lexington_va","as",today=False) as g:
    g.route("**/today_data.js*",lambda r:r.abort()); g.evaluate("()=>troutToday.set(true,null)"); g.wait_for_timeout(2500); g.evaluate("([x,y,z])=>__O.map.jumpTo({center:[x,y],zoom:z})",[-79.97,37.9,10.6]); quietly(g,6000)
    print("not loaded:",g.evaluate("troutToday.note()"),"| list value",g.evaluate("troutToday.scored(50,100)"),"| shown:",g.evaluate("(document.getElementById('td-note')||{}).textContent")); g.screenshot(path="shots/failed.png")
