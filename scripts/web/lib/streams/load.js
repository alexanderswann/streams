// The pages' big files, kept gzip-compressed on the site (2026-11-25; GitHub Pages' 1 GB limit, and a saved area's room on
// the phone). publish_site.sh (weblib.py pack) publishes each of them as <name>.gz, the very bytes of <name> compressed;
// output/ keeps the plain files. A page asks for its files by their plain names:
//   StreamsLoad(names, done)   fetches every file at once, then, once the page is parsed, runs them in the order given,
//                              each as the plain <script> would run, and calls done(the names that didn't load); those
//                              are also named in a note at the top of the page
//   StreamsLoad.script(name)   one file later on (routes_data.js on the first tap on a reach): a promise, rejected when
//                              the file doesn't load
//   StreamsLoad.prefetch(names)  start fetching now (high in a page's <head>, before its big libraries), for a later
//                              StreamsLoad or StreamsLoad.script of the same names: a plain <script src> used to start
//                              then too, found early by the browser's preload scanner
//   StreamsLoad.ready(names, base)  the same, and a promise: kept once every file is here, rejected when one doesn't come
// A request that fails (no connection, a dropped one, a busy server: 429, 5xx) is made again twice, after 0.7 and 2.5 s, and
// one that failed is forgotten, so that the next to ask for the file has it fetched again (2026-12-30: a region first met
// without a connection stayed a white page after it was back).
// Over the web a file comes from <name>.gz, unpacked by the browser's DecompressionStream (Safari 16.4, Chrome 80,
// Firefox 113 and later) as it downloads; an older browser unpacks it with inflate.js beside this file. Opened from disk
// (file://), or where no .gz is beside the page (a local server on output/), the plain <name> runs from a <script> tag.
// A page and its files are one build (2026-12-31). The files name a creek by its line number, and a new build of a map numbers
// its lines anew: a page left open over a publish took the new today_data.js when its first creek was tapped, and 62 % of the
// creeks in dangerous water lost that warning to another creek's; a page loaded within 10 minutes of a visit to the build
// before got that one's files from the browser's HTTP cache. So weblib.pack writes each file's mark, the hash of its bytes,
// into the pages of its folder (<script id="streams-files" type="application/json">):
//   the address    <file>?v=<mark>, which no cache holds another build's copy under
//   the answer     a file whose bytes aren't the page's own is asked for once more, past the caches, and is never run
//   then           the page is of a build the site no longer has: it says so and loads itself again, once
// A page without marks (output/, a page opened from disk) loads its files as before.
//   StreamsLoad.marks(base, m)   the marks of a folder's files (onemap.js, for a region it fetched the page of)
//   StreamsLoad.marked(address)  the address with its mark; .markOf(address) the mark, null where none is known
//   StreamsLoad.digest(bytes)    the hash as weblib.py writes it; null where the browser has none (http:// on a LAN)
//   StreamsLoad.changed(address) the site has another build of this file: the page says so and loads again
// Used by 06_map.py's 2D page (map3d_data.js, then stream_map.js: folium's script with the 2D map's own layers) and 3D
// page (map3d_data.js, map3d_layers.js), the creek profiles (profiles_data.js), map_routes.js (routes_data.js) and
// map_land.js (land_data.js, parcels_data.js) and map_coverage.js (coverage_data.js).
(function () {
  if (window.StreamsLoad) return;
  const HTTP = /^https?:$/.test(location.protocol);
  const {setTimeout, clearTimeout} = window;      // the browser's own: onemap.js ends a region's timers with it
  const HERE = (document.currentScript && document.currentScript.src) || location.href;
  const times = {};                               // per file: when it was fetched and when it ran (performance.now(), ms)
  let inflater = null;
  // address -> its fetch, started by prefetch and taken by the first run. A name means the file beside the page as its
  // address is when the file is asked for: the one map (onemap.js) goes from region to region and its address with it
  const pending = {}, at = (name, base) => new URL(name, base || location.href).href;
  const get = name => { const u = at(name), p = pending[u] || load(u); delete pending[u]; return p; };
  function ahead(u) {
    if (!pending[u]) { const p = pending[u] = load(u), off = () => { if (pending[u] === p) delete pending[u]; }; p.then(b => { if (!b) off(); }, off); }
    return pending[u];
  }
  const sleep = ms => new Promise(ok => setTimeout(ok, ms));
  const MARKS = {}, folder = u => new URL(".", u.split(/[?#]/)[0]).href;       // folder -> {file: its mark}
  const marks = (base, m) => { MARKS[folder(base)] = m || {}; };
  const markOf = u => { const p = u.split(/[?#]/)[0], b = folder(p); return (MARKS[b] || {})[p.slice(b.length)] || null; };
  const marked = u => { const m = markOf(u); return m ? u + (u.includes("?") ? "&" : "?") + "v=" + m : u; };
  const digest = async b => window.crypto && crypto.subtle
    ? [...new Uint8Array(await crypto.subtle.digest("SHA-256", b))].slice(0, 8).map(x => x.toString(16).padStart(2, "0")).join("") : null;
  try { const t = document.getElementById("streams-files"); if (t) marks(location.href, JSON.parse(t.textContent)); }
  catch (e) { console.warn("streams-files: " + e); }
  // is this blob the page's own build's? (sum: of the packed bytes, put on it as it came; none known: taken as it is)
  const own = (u, b) => { const m = markOf(u + ".gz"); return !b || !b.sum || !m || b.sum === m; };
  async function load(u) {
    for (const ms of [700, 2500, 0]) {
      try {
        const b = await fetchGz(u);
        if (own(u, b)) return b;
        const c = await fetchGz(u, true);           // past the caches: is the page's own build there after all?
        if (own(u, c)) return c;
        changed(u);
        throw Object.assign(new Error(u.replace(/^.*\//, "") + ": the site has another build's"), {other: true});
      } catch (e) { if (!ms || e.stalled || e.other || !navigator.onLine) throw e; }
      await sleep(ms);
    }
  }
  // The site has another build of this map than the page. Once per page and ten minutes it loads itself again (the page asked
  // of the site itself first, so that the reload doesn't get the browser's copy); where that didn't help, it says so and
  // leaves it to a tap: never a loop
  // Never over words somebody is writing (a saved place's note, the fishing log, the letter to an owner, the search): with a field
  // in use, one not empty in sight, or one changed in a closed panel, with a distance being measured, or where a part of the page
  // says it holds something unfinished (StreamsLoad.hold(name, () => true): map_triplog.js), it leaves the reload to a tap
  const holds = {};
  const TEXT = "textarea, [contenteditable]:not([contenteditable=false]), input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=button]):not([type=submit]):not([type=hidden]):not([type=file])";
  const writing = () => !!(window.mapTools && mapTools.measuring && mapTools.measuring()) || Object.values(holds).some(f => { try { return f(); } catch (e) { return false; } }) || [...document.querySelectorAll(TEXT)].some(e => {
    const v = (e.value === undefined ? e.textContent : e.value).trim(), seen = e.getClientRects().length > 0;
    return seen && (e === document.activeElement || !!v) || !!v && e.defaultValue !== undefined && v !== e.defaultValue.trim();
  });
  let told = false;
  function changed(u) {
    if (told) return;
    told = true;
    const key = "streams-updated/" + folder(u), id = JSON.stringify(MARKS[folder(u)] || {});
    let again = true, held = writing();
    try {
      const was = JSON.parse(sessionStorage.getItem(key) || "null");
      again = !!was && was.id === id && Date.now() - was.t < 600e3;
      if (!again && !held) sessionStorage.setItem(key, JSON.stringify({id, t: Date.now()}));
    } catch (e) { again = true; }                    // (nowhere to remember it: no reload by itself)
    const d = say(held ? "This map was updated. Finish what you are doing, then load it again: until then new cards can miss today's water." : again ? "This map is being updated right now. Try again in a minute."
      : navigator.onLine === false ? "No connection. Loading your saved copy of this map…" : "This map was updated. Loading the new one…");
    const fresh = () => Promise.race([fetch(location.href.split("#")[0], {cache: "reload"}).then(r => r.text()).catch(() => {}), sleep(6000)]);
    const button = () => {
      const b = document.createElement("button");
      b.textContent = "Load it again";
      b.style.cssText = "margin-left:8px;font:inherit;font-weight:600;padding:6px 10px;border-radius:8px;border:1px solid #f0c36d;background:#fff";
      b.onclick = () => { b.disabled = true; fresh().then(() => location.reload()); };
      d.appendChild(b);
    };
    if (held || again) return button();
    // (somebody can have begun to write while the page was on its way)
    fresh().then(() => sleep(400)).then(() => { if (writing()) { d.textContent = "This map was updated. Finish what you are doing, then load it again."; button(); } else location.reload(); });
  }

  // a classic script from src: true once it ran (an error inside it is reported as any script's), false if it didn't load
  function tag(src) {
    return new Promise(ok => {
      const s = document.createElement("script");
      s.src = src;
      s.async = false;
      s.onload = () => { s.remove(); ok(true); };
      s.onerror = () => { s.remove(); ok(false); };
      document.head.appendChild(s);
    });
  }
  const gz = b => b.length > 1 && b[0] === 0x1f && b[1] === 0x8b;

  // <name>.gz unpacked, as a Blob; null where there is none (then the plain file runs); an error where it didn't come: also
  // when nothing of it has come for 20 s (a bar of signal and no data)
  async function fetchGz(name, anew) {
    if (!HTTP) return null;
    const stop = new AbortController();
    let t = 0, late = false;
    const alive = () => { clearTimeout(t); t = setTimeout(() => { late = true; stop.abort(); }, 20000); };
    try { alive(); return await unpack(name, stop.signal, alive, anew); }
    catch (e) { if (late) { e = new Error("nothing came for 20 s"); e.stalled = true; } throw e; }
    finally { clearTimeout(t); }
  }
  async function unpack(name, signal, alive, anew) {
    const r = await fetch(marked(name + ".gz"), {signal, ...(anew ? {cache: "reload"} : {})});
    if (r.status === 408 || r.status === 429 || r.status >= 500) throw new Error("the server answered " + r.status);
    if (!r.ok) return null;
    // all of it first: whether it is the page's own build's is known by its hash alone, before anything of it runs
    const parts = [];
    if (r.body && r.body.getReader) {
      const rd = r.body.getReader();
      for (;;) { const {done, value} = await rd.read(); alive(); if (done) break; parts.push(value); }
    } else parts.push(new Uint8Array(await r.arrayBuffer()));
    const all = new Blob(parts), head = new Uint8Array(await all.slice(0, 2).arrayBuffer());
    // (its first bytes say whether it is gzip at all: a server that sends it with Content-Encoding: gzip has the browser
    // unpack it on the way, and then its hash says nothing)
    if (!gz(head)) return all;
    const buf = await all.arrayBuffer();
    let out;
    if (typeof DecompressionStream === "function") out = await new Response(all.stream().pipeThrough(new DecompressionStream("gzip"))).blob();
    else {
      if (!inflater) inflater = tag(new URL("inflate.js", HERE).href).then(() => window.StreamsInflate || null);
      const inf = await inflater;
      if (!inf) throw new Error("inflate.js did not load");
      out = new Blob([inf.gunzip(new Uint8Array(buf))]);
    }
    out.sum = await digest(buf);
    return out;
  }

  async function run(name, got) {
    let blob = null, other = false;
    const src = at(name);
    try {
      blob = await got;
      if (!own(src, blob)) blob = await load(src);     // (fetched before its page was here to say which build is its own)
    } catch (e) {          // (a fetch that began before the page asked for it, without a connection perhaps: once more now)
      other = !!e.other;
      if (!other) try { blob = await load(src); } catch (e) { other = !!e.other; console.warn(name + ".gz: " + e); }
    }
    times[name] = {fetched: Math.round(performance.now())};
    let ok = false;
    if (blob) {
      const url = URL.createObjectURL(new Blob([blob], {type: "text/javascript;charset=utf-8"}));
      ok = await tag(url);
      URL.revokeObjectURL(url);
    }
    if (!ok && !other) ok = await tag(src);
    times[name].ran = Math.round(performance.now());
    return ok;
  }

  function say(text) {
    const d = document.createElement("div");
    d.setAttribute("role", "alert");
    d.style.cssText = "position:fixed;z-index:100000;left:50%;top:10px;transform:translateX(-50%);max-width:90%;" +
      "background:#fff3bf;color:#5c3c00;border:1px solid #f0c36d;border-radius:8px;padding:8px 12px;" +
      "font:13px/1.4 system-ui,-apple-system,sans-serif;box-shadow:0 2px 10px rgba(0,0,0,.2)";
    d.textContent = text;
    (document.body || document.documentElement).appendChild(d);
    return d;
  }
  const note = failed => { if (!told) say("Part of this page didn't load (" + failed.join(", ") + "). Check the connection and reload the page."); };

  const parsed = () => document.readyState !== "loading" ? Promise.resolve()
    : new Promise(r => document.addEventListener("DOMContentLoaded", r, {once: true}));

  function StreamsLoad(names, done) {
    const got = names.map(get);
    got.forEach(p => p.catch(() => {}));            // handled in run(), in order
    return parsed().then(async () => {
      const failed = [];
      for (let i = 0; i < names.length; i++) if (!(await run(names[i], got[i]))) failed.push(names[i]);
      if (failed.length) note(failed);
      if (done) try { done(failed); } catch (e) { setTimeout(() => { throw e; }); }   // reported as the page's error
      return failed;
    });
  }
  StreamsLoad.script = name => run(name, get(name)).then(ok => { if (!ok) throw new Error(name + " did not load"); });
  // (base: the folder of a region the map is heading into)
  StreamsLoad.prefetch = (names, base) => names.forEach(n => { ahead(at(n, base)).catch(() => {}); });
  StreamsLoad.ready = (names, base) => Promise.all(names.map(async n => {
    const u = at(n, base);
    if (await ahead(u) || !HTTP) return;
    const r = await fetch(marked(u));               // no .gz beside the page: the plain file
    if (!r.ok) throw new Error(`${n}: the server answered ${r.status}`);
    pending[u] = r.blob();
    await pending[u];
  }));
  StreamsLoad.times = times;
  Object.assign(StreamsLoad, {marks, markOf, marked, digest, changed, writing, hold: (name, f) => { holds[name] = f; }});
  window.StreamsLoad = StreamsLoad;
})();
