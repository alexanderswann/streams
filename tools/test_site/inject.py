"""Mark a copy of the site as the test version, before weblib.py packs it (deploy.sh); INJECT_KIND=sandbox marks it as
the sandbox instead (tools/sandbox: "SANDBOX", its own prefix "streams-sandbox/", a purple bar).
    python inject.py <docs> <live url> <state json>
Everything added to a page sits between <!--site-mark-head--> / <!--site-mark-bar--> and their closing marks, so
strip() takes it out again exactly (tools/sandbox/port.py).
- Every HTML page: noindex, "TEST · " in its title, a "TEST VERSION" bar with a link to the same page on the live site,
  and, first in its <head>, the storage shim below. The bar takes its own room at the top: the pages' top bars (placed
  at var(--top)) move down by its height, so it covers none of the page (2026-12-02).
  A map with a line in notes.txt has it in that bar and on the index: what a visitor must know of its page today.
- sw.js: the same shim at its top. The test site shares the live site's origin (alexanderswann.github.io), so without
  it the two would share localStorage (the last map, saved maps, My Waters, gauge readings), the offline caches
  ("streams-files-v1" ...) and BroadcastChannels. The shim prefixes every key, cache and channel name with
  "streams-test/", so nothing on the test site reads or changes the live site's. (Their service workers are apart
  already: each one's scope is its own folder.)
- manifest.webmanifest: "TEST " before its names (an app added to the home screen says which it is).
- index.html: the site's front page where the deploy made one (13_overview.py: #om-areas), marked like the others; the test
  site's own page, saying what this deploy holds (the state json), is test.html then, and index.html before.
"""
import html, json, os, re, sys

KINDS = {"test": dict(prefix="streams-test/", label="TEST VERSION", title="TEST · ", app="TEST ", color="#c2410c",
                      what="test version", intro="Changes are tried here before they go to the"),
         "sandbox": dict(prefix="streams-sandbox/", label="SANDBOX", title="SANDBOX · ", app="SANDBOX ", color="#6d28d9",
                         what="sandbox", intro="A copy of the site for trying cosmetic changes; nothing here changes the")}
K = KINDS[os.environ.get("INJECT_KIND", "test")]
P = K["prefix"]
SHIM = """(function () {   // the test site's storage, apart from the live site's on the same origin (tools/test_site)
  var P = "%s";
  try {
    var S = Storage.prototype, g = S.getItem, s = S.setItem, r = S.removeItem, k = S.key;
    S.getItem = function (x) { return g.call(this, P + x); };
    S.setItem = function (x, v) { return s.call(this, P + x, v); };
    S.removeItem = function (x) { return r.call(this, P + x); };
    S.clear = function () { for (var i = this.length - 1; i >= 0; i--) { var n = k.call(this, i); if (n && n.indexOf(P) === 0) r.call(this, n); } };
  } catch (e) {}
  try {
    if (self.caches) {
      var C = CacheStorage.prototype, o = C.open, d = C["delete"], h = C.has, ks = C.keys;
      C.open = function (n) { return o.call(this, P + n); };
      C["delete"] = function (n) { return d.call(this, P + n); };
      C.has = function (n) { return h.call(this, P + n); };
      C.keys = function () { return ks.call(this).then(function (a) { return a.filter(function (n) { return n.indexOf(P) === 0; }).map(function (n) { return n.slice(P.length); }); }); };
      C.match = function (q, opt) {
        var me = this;
        if (opt && opt.cacheName) return o.call(me, P + opt.cacheName).then(function (c) { return c.match(q, opt); });
        return me.keys().then(function (ns) { return ns.reduce(function (p, n) { return p.then(function (got) { return got || o.call(me, P + n).then(function (c) { return c.match(q, opt); }); }); }, Promise.resolve(undefined)); });
      };
    }
  } catch (e) {}
  try {
    if (self.BroadcastChannel) { var B = self.BroadcastChannel; self.BroadcastChannel = function (n) { return new B(P + n); }; self.BroadcastChannel.prototype = B.prototype; }
  } catch (e) {}
})();
""" % P
BAR_H = 22          # px the pages' top bars move down to sit clear of the test bar (the bar is 20 px tall)
BAR = """<!--site-mark-bar--><script>(function () {   // the test site's bar (tools/test_site)
  function bar() {
    if (document.getElementById("test-site-bar")) return;
    var d = document.createElement("div"); d.id = "test-site-bar";
    d.setAttribute("style", "position:fixed;top:env(safe-area-inset-top,0);left:50%%;transform:translateX(-50%%);z-index:2147483647;" +
      "background:%s;color:#fff;font:600 11px/17px -apple-system,system-ui,sans-serif;padding:1px 9px 2px;height:20px;box-sizing:border-box;" +
      "border-radius:0 0 7px 7px;box-shadow:0 1px 4px rgba(0,0,0,.35);white-space:nowrap;letter-spacing:.03em");
    var a = document.createElement("a"); a.href = "%s" + location.pathname.replace(/^.*?\\/%s/, "").replace(/__\\w+\\//, "/") + location.hash;
    a.textContent = "live map"; a.setAttribute("style", "color:#fff;text-decoration:underline");
    // the place looked at now: the address changes with no page load (lib/streams/onemap.js)
    a.addEventListener("click", function () {
      var t = /\\/streams-\\w+\\/(.*)$/.exec(location.pathname);
      if (t) a.href = a.href.replace(/(\\/streams\\/).*$/, "$1") + t[1].replace(/^test\\.html$/, "").replace(/__\\w+\\//, "/") + location.hash;
    });
    d.appendChild(document.createTextNode("%s \\u00b7 ")); d.appendChild(a);
    document.body.appendChild(d);
    room();
    // the map's layout (map_shell.js) sets its own --top on <body> when it starts: room again after it does
    new MutationObserver(room).observe(document.body, {attributes: true, attributeFilter: ["class"]});
    window.addEventListener("load", room);
  }
  // Room for the bar: the pages place their top bars at var(--top) (the phone's safe area, map_shell.js and
  // profiles.html); the page's own --top plus the bar's height goes on <body>, so they sit just under the bar
  function room() {
    var b = document.body;
    b.style.removeProperty("--top");
    var t = getComputedStyle(b).getPropertyValue("--top").trim();
    if (t) b.style.setProperty("--top", "calc(" + t + " + %dpx)");
  }
  if (document.body) bar(); else document.addEventListener("DOMContentLoaded", bar);
})();</script><!--/site-mark-bar-->
"""
HEAD = ('<!--site-mark-head--><meta name="robots" content="noindex, nofollow">\n<script>' + SHIM + "</script><!--/site-mark-head-->\n")


def notes(path=os.path.join(os.path.dirname(os.path.realpath(__file__)), "notes.txt")):
    """{map: a few words} (notes.txt, "<map> <words>" a line): short enough for one line on a phone (NOTE_MAX)."""
    out = {}
    for line in open(path, encoding="utf-8") if os.path.exists(path) and K["label"] == "TEST VERSION" else []:
        m, _, words = line.split("#")[0].strip().partition(" ")
        if words:
            assert len(words) <= NOTE_MAX and not re.search(r'["\\\\<>]', words), f"notes.txt: {words!r}: {NOTE_MAX} plain characters at most"
            out[m] = words.strip()
    return out


NOTE_MAX = 44


def strip(t):
    """A page as it was before page() marked it (its title too)."""
    t = re.sub(r"\n<!--site-mark-head-->.*?<!--/site-mark-head-->\n", "", t, count=1, flags=re.S)
    t = re.sub(r"<!--site-mark-bar-->.*?<!--/site-mark-bar-->\n", "", t, count=1, flags=re.S)
    return re.sub(r"<title>" + re.escape(html.escape(K["title"], quote=False)) + "|<title>" + re.escape(K["title"]), "<title>", t, count=1)


def page(path):
    t = open(path, encoding="utf-8").read()
    if "test-site-bar" in t:
        return False
    note = notes().get(os.path.relpath(path, docs).split(os.sep)[0])
    bar_ = BAR % (K["color"], live, P.replace("/", "\\/"), f"TEST \\u00b7 {note}" if note else K["label"], BAR_H)
    m = re.search(r"<head[^>]*>", t, re.I)
    t = (t[:m.end()] + "\n" + HEAD + t[m.end():]) if m else HEAD + t
    t = re.sub(r"<title>(.*?)</title>", lambda x: f"<title>{K['title']}{x.group(1)}</title>", t, count=1, flags=re.S | re.I)
    i = t.lower().rfind("</body>")
    t = (t[:i] + bar_ + t[i:]) if i >= 0 else t + bar_
    open(path, "w", encoding="utf-8").write(t)
    return True


def index():
    maps = state["maps"] + state.get("extra", [])      # (extra: a build with a page of its own, deploy.sh)
    rows = "".join(f'<li><b>{html.escape(m)}</b>: <a href="{m}/stream_map.html">2D map</a> · '
                   f'<a href="{m}/stream_map_3d.html">3D map</a> · <a href="{m}/profiles.html">creek profiles</a> '
                   f'<span class="m">({html.escape(state["rebuilt"].get(m, ""))})</span>'
                   + (f'<br><b>Note:</b> {html.escape(notes()[m])}' if m in notes() else "") + '</li>' for m in maps)
    pats = "".join(f"<li><code>{html.escape(p['name'])}</code> <span class='m'>md5 {p['md5'][:12]}</span></li>"
                   for p in state["patches"]) or "<li>none: plain main</li>"
    t = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stream maps ({K["what"]})</title>
<style>body{{font:15px/1.5 -apple-system,system-ui,sans-serif;margin:0;padding:28px 16px;max-width:680px;margin:auto;
background:#fff;color:#1c1c1c}} h1{{font-size:21px;margin:.2em 0}} .m{{color:#666;font-size:13px}} code{{font-size:13px}}
li{{margin:.35em 0}} @media (prefers-color-scheme:dark){{body{{background:#161616;color:#e8e8e8}} a{{color:#8ab4ff}} .m{{color:#aaa}}}}</style>
</head><body><h1>Stream maps: {K["what"]}</h1>
<p>{K["intro"]} <a href="{live}">live maps</a>. Saved maps and settings here are
kept apart from the live site's.</p>
<ul>{rows}</ul>
<p class="m">Deployed {html.escape(state["deployed"])} · main <code>{html.escape(state["main"])}</code> ·
built from baseline {html.escape(state["baseline"])}</p>
<p>Patches on top of main:</p><ul>{pats}</ul>
</body></html>
"""
    front = os.path.join(docs, "index.html")
    has = os.path.exists(front) and 'id="om-areas"' in open(front, encoding="utf-8").read()
    open(os.path.join(docs, "test.html") if has else front, "w", encoding="utf-8").write(t)


if __name__ == "__main__":
  docs, live, state_path = sys.argv[1], sys.argv[2].rstrip("/") + "/", sys.argv[3]
  state = json.load(open(state_path))
  index()
  n = 0
  for d, _, fs in os.walk(docs):
      for f in fs:
          if f.endswith(".html"):
              n += page(os.path.join(d, f))
  sw = os.path.join(docs, "sw.js")
  if os.path.exists(sw):
      t = open(sw, encoding="utf-8").read()
      if P not in t[:2000]:
          open(sw, "w", encoding="utf-8").write(SHIM + t)
  mf = os.path.join(docs, "manifest.webmanifest")
  if os.path.exists(mf):
      m = json.load(open(mf))
      for k in ("name", "short_name"):
          if k in m and not str(m[k]).startswith(K["app"]):
              m[k] = K["app"] + m[k]
      json.dump(m, open(mf, "w"), indent=1)
  print(f"inject: {n} page(s) marked; sw.js and the manifest; index.html written")
