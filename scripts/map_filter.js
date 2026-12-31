// Stream filters at the top of the area maps' "View & layers" panels (the user, 2026-11-24: "add the ability to filter
// by stream order/size and fish score"; asked, they chose a minimum fish score, not a range, and the drainage area for
// the size, not the stream order). The fish score has a slider with one thumb, the least score shown. The drainage has
// one with two thumbs, the least and the most drainage shown (the user, 2026-11-25: "i want to be able to filter out
// big streams and small streams not just filter out the smaller ones"). The streams outside them, by the fish score and
// drainage their popups show, leave the map (their lines, casings and names; on the 2D map their part of the best-water
// highlight too); everything else, the popups of the streams still shown included, works as before. The maps open
// unfiltered. The filter goes along with the switch between the 2D and 3D maps in the link, after the layers
// (layer_order.js: layerLink), as "&fish=60&sqmi=5-25" ("&sqmi=5": 5 sq mi or more, "&sqmi=0-25": 25 or less), and is
// read when the page opens, as the layers are. While it is on, a note by the layer panel says so ("Streams filtered:
// fish score 60+, drainage 5–25 sq mi" and the miles still shown, with a × that shows them all again), so a filtered map
// isn't taken for a sparse one.
// The trout species (the user, 2026-11-25, after onWater's species layers): a choice of the species this map's data
// names (any, brook, brown, rainbow, cutthroat, lake trout: only those some stream here has), which keeps the streams
// with evidence of it: a trout record naming it (a survey, a stocking, an iNaturalist sighting) or a designated water
// naming it (an area where brook trout are expected, a state's brook trout or cutthroat waters, a stream listed with it). "Recorded
// only" leaves out the streams only designated for it. Each reach carries its species as "sp" (06_map.py, from
// 11_context.py and troutspecies.py: B brook, N brown, R rainbow, C cutthroat, L lake trout; a capital where a record
// names it, with the latest year, "B2018", the small letter where a designation does); the popups' "Species" line
// says which, for each ("brook trout: recorded 2018, designated"). In the link: "&trout=brook", "&trout=brook-recorded".
// The lakes too (the user, 2026-11-30: "if graying exist in any of the lakes or streams put them as a filter here, they
// are in a lake in the wyoming map"): grayling joined the species (G), the buttons are the species this map's streams or
// lakes name, and while one is chosen the lakes whose fish list names it stay as they are and the others are dimmed
// (lakeExpr, map3d.html). A lake carries "sp" in the same code (maplakes.py: a capital where a dated record at it names
// the species, the small letter where the agency's list of its game fish does); the page passes the counts per species
// (lakeSpecies: [lakes with any, lakes a record names it in]) for the line under the filters and the note.
// All salmonids (the user, 2026-12-02: "yes add dolly Varden and Arctic char and add salmon, add salmon to all of the
// other locations too if they have them", then "i want all all salmonids and char"): F golden trout, S steelhead (its
// own choice, the user: "Own button"), I Gila, J Apache, X Mexican golden trout, T bull trout, D Dolly Varden, H Arctic
// char, K Chinook, O coho, Y sockeye, E kokanee, P pink, U chum, A Atlantic salmon, W whitefish, Q cisco, read like the
// trout (troutspecies.py, 11_context.py: a record naming one, or a water a source lists for it: StreamNet's
// distribution in the western states). The buttons come in rows by group (Trout, Char, Salmon, Grayling, whitefish);
// the choice is "Species". In the link: "&trout=chinook" as for the trout.
// The mean annual flow (the user, 2026-11-25, after the r/bluelining thread whose anglers like 3-15 cfs blue lines): a
// second two-thumb slider like the drainage's, in cfs (any, 0.5, 1, 3, 5, 10, 15, 25, 50, 100, any), on the flow the
// popups' specs line shows ("q", map_specs.js / streamspecs.py). A stream with no flow figure can't be placed, so it
// leaves the map while a flow limit is set, and the slider says so. In the link: "&cfs=3-15" ("&cfs=3", "&cfs=0-15").
// Shown only where the reaches carry q.
// Which score (the user, 2026-12-01: "Second score + toggle"): the fish-score key's Wild / Stocked / Best of the two
// (map3d.html) sets it here (setScore), so the fish score slider, the miles it counts and the note read the chosen score:
// the fish score (fs, the wild-trout score), the stocked-trout score (ss, stocked.py; a reach without one has none) or
// the better of the two. It goes along in the link as "&score=stocked" / "&score=best" (none: wild).
// The drive time (2026-12-28, of Andrew's ideas): a slider with one thumb, the longest drive shown (15 min to 4 h, as far
// as this map's own drives go, or any), on the drive the popups show ("dm", creekfacts.py). In the link: "&drive=60" (min).
// Shown only where the page says how long the drives here are (init's drive).
// Public access (2026-12-30, of Andrew's wishes): "Public access" keeps a creek where a bank is public land for some of the way or the
// state lists it as open (map_public.js publicOpen), "All public land" where all of it is. On the land letter of each reach ("ld",
// tiles.py). A creek with no land record can't be placed: it leaves the map while this is on, and the filter says so. In the link:
// "&access=public", "&access=all". Shown only where the reaches carry the letter (init's access).
// The stream type (2026-12-30, of Andrew's wishes): Limestone, Spring creek, Tailwater or Freestone, those this map has, from facts.js
// (12b_facts.py; map_facts.js types()), the ones that are only probably one with them. A creek whose type isn't known leaves the map while
// one is chosen, and the filter says so. In the link: "&type=limestone". The row comes in once facts.js is read (after the first view is drawn); a map without it has none.
// Shared by the 2D and the 3D page (map3d.html), inlined by pages.py: the page says where the sliders and the
// note go and how it hides a stream (init below). Its styles are its own (the end of this file).
window.streamFilter = (function () {
  const FISH = [0, 100, 5];                              // the fish score slider: from, to, step (0: any)
  // the two-thumb sliders: the drainage (sq mi) and the mean annual flow (cfs). Each: its steps (0: any), the state's
  // keys for its least and most, its name, and its unit. Its last place, past the last step: no most
  const RANGES = {
    sqmi: {steps: [0, 0.5, 1, 2, 5, 10, 25, 50, 100], lo: "sqmi", hi: "sqmax", name: "Drainage", unit: "sq mi"},
    cfs: {steps: [0, 0.5, 1, 3, 5, 10, 15, 25, 50, 100], lo: "cfs", hi: "cfsmax", name: "Mean flow", unit: "cfs"}};
  const TOP = k => RANGES[k].steps.length;
  // the drive slider's places (minutes), trimmed in init to those that leave something out here; past the last: any
  let DRIVES = [15, 30, 45, 60, 90, 120, 150, 180, 240];
  const hm = m => m < 60 ? `${m}\u00a0min` : `${Math.floor(m / 60)}${m % 60 === 30 ? "½" : ""}\u00a0h`;
  const KM2 = 2.589988;                                  // km² in a sq mi: the reaches carry km² (06_map.py "a")
  const THUMB = 26;                                      // the sliders' thumb, px (the tick labels sit under its centre)
  // the species (troutspecies.py): key, the reaches' code letter, the name, the button's word, its group (GROUPS: one row
  // of buttons each, in this order)
  const GROUPS = ["Trout", "Char", "Salmon", "Grayling, whitefish"];
  const SPECIES = [["rainbow", "R", "rainbow trout", "Rainbow", 0], ["golden", "F", "golden trout", "Golden", 0],
                   ["steelhead", "S", "steelhead", "Steelhead", 0], ["cutthroat", "C", "cutthroat trout", "Cutthroat", 0],
                   ["brown", "N", "brown trout", "Brown", 0], ["gila", "I", "Gila trout", "Gila", 0],
                   ["apache", "J", "Apache trout", "Apache", 0], ["mexgolden", "X", "Mexican golden trout", "Mexican golden", 0],
                   ["brook", "B", "brook trout", "Brook", 1], ["lake", "L", "lake trout", "Lake trout", 1],
                   ["bull", "T", "bull trout", "Bull trout", 1], ["dolly", "D", "Dolly Varden", "Dolly Varden", 1],
                   ["arcticchar", "H", "Arctic char", "Arctic char", 1],
                   ["chinook", "K", "Chinook salmon", "Chinook", 2], ["coho", "O", "coho salmon", "Coho", 2],
                   ["sockeye", "Y", "sockeye salmon", "Sockeye", 2], ["kokanee", "E", "kokanee", "Kokanee", 2],
                   ["pink", "P", "pink salmon", "Pink", 2], ["chum", "U", "chum salmon", "Chum", 2],
                   ["atlantic", "A", "Atlantic salmon", "Atlantic salmon", 2],
                   ["grayling", "G", "grayling", "Grayling", 3], ["whitefish", "W", "whitefish", "Whitefish", 3],
                   ["cisco", "Q", "cisco", "Cisco", 3]];
  const SPC = Object.fromEntries(SPECIES.map(([k, c]) => [k, c])), SPN = Object.fromEntries(SPECIES.map(([k, , n]) => [k, n]));
  // the kinds (troutspecies.KINDS: a subspecies, a run, a whitefish species): id -> [its species, its name, its
  // scientific name]. A reach carries them as "ssp" (06_map.py): ",SNC2019,yct,", the id in capitals with the latest
  // year where a record names it, small where a designated water does. A species chosen shows a row of the kinds of it
  // this map's streams or lakes name (the user, 2026-12-02: a kind gets a choice only where a source names it there)
  const KINDS = {
    cri: ["rainbow", "coastal rainbow", "O. mykiss irideus"], rbc: ["rainbow", "Columbia River redband", "O. mykiss gairdneri"],
    rbg: ["rainbow", "Great Basin redband", "O. mykiss newberrii"], rbs: ["rainbow", "McCloud River (Sacramento) redband", "O. mykiss stonei"],
    rbh: ["rainbow", "Sheepheaven redband", "O. mykiss ssp."], elr: ["rainbow", "Eagle Lake rainbow", "O. mykiss aquilarum"],
    krr: ["rainbow", "Kern River rainbow", "O. mykiss gilberti"], rbd: ["rainbow", "redband", "O. mykiss ssp."],
    mxr: ["rainbow", "rainbow trout of Mexico", "O. mykiss ssp."], gsk: ["golden", "California golden (South Fork Kern)", "O. mykiss aguabonita"],
    glk: ["golden", "Little Kern golden", "O. mykiss whitei"], sts: ["steelhead", "summer run", ""],
    stw: ["steelhead", "winter run", ""], cks: ["chinook", "spring run", ""],
    ckm: ["chinook", "summer run", ""], ckf: ["chinook", "fall run", ""],
    ckw: ["chinook", "winter run", ""], cct: ["cutthroat", "coastal", "O. clarkii clarkii"],
    wct: ["cutthroat", "westslope", "O. clarkii lewisi"], yct: ["cutthroat", "Yellowstone", "O. clarkii bouvieri"],
    snc: ["cutthroat", "Snake River finespotted", "O. clarkii behnkei"], bct: ["cutthroat", "Bonneville", "O. clarkii utah"],
    crc: ["cutthroat", "Colorado River", "O. clarkii pleuriticus"], gbc: ["cutthroat", "greenback", "O. clarkii stomias"],
    yfc: ["cutthroat", "yellowfin", "O. clarkii macdonaldi"], rgc: ["cutthroat", "Rio Grande", "O. clarkii virginalis"],
    lct: ["cutthroat", "Lahontan", "O. clarkii henshawi"], pct: ["cutthroat", "Paiute", "O. clarkii seleniris"],
    alc: ["cutthroat", "Alvord", "O. clarkii alvordensis"], whc: ["cutthroat", "Whitehorse Basin", "O. clarkii ssp."],
    hct: ["cutthroat", "Humboldt", "O. clarkii ssp."], tar: ["arcticchar", "Taranets char", "S. alpinus taranetzi"],
    sun: ["arcticchar", "Sunapee trout", "S. alpinus oquassa"], mwf: ["whitefish", "mountain whitefish", "Prosopium williamsoni"],
    lwf: ["whitefish", "lake whitefish", "Coregonus clupeaformis"], blw: ["whitefish", "Bear Lake whitefish", "Prosopium abyssicola"],
    bwf: ["whitefish", "Bonneville whitefish", "Prosopium spilonotus"], hwf: ["whitefish", "humpback whitefish", "Coregonus pidschian"],
    rwf: ["whitefish", "round whitefish", "Prosopium cylindraceum"], bci: ["cisco", "Bonneville cisco", "Prosopium gemmifer"]};
  const st = {fish: 0, access: "", drive: 0, sqmi: 0, sqmax: 0, cfs: 0, cfsmax: 0, type: "", sp: "", kd: "", rec: false, score: ""};   // 0 or "": no limit
  const NONE = {fish: 0, access: "", drive: 0, sqmi: 0, sqmax: 0, cfs: 0, cfsmax: 0, type: "", sp: "", kd: "", rec: false, score: ""};
  // the chosen score: "" wild (the fish score), "s" stocked, "b" the better of the two; its value on a reach (null:
  // none, a reach with no stocked score under "s"), its MapLibre expression (-1: none) and its name
  const SCORES = {"": "wild score", s: "stocked score", b: "best score", n: "native score", g: "bigger score", kb: "brook trout score", kn: "brown trout score", kr: "rainbow trout score", kc: "cutthroat trout score"};       // (n, g: map_kinds.js)
  const scoreOf = p => st.score === "s" ? (p.ss == null ? null : +p.ss)
    : st.score === "b" ? Math.max(+p.fs || 0, p.ss == null ? 0 : +p.ss) : troutKinds.has(st.score) ? troutKinds.of(p, st.score) : +p.fs;
  const FSX = ["to-number", ["get", "fs"], 0], SSX = ["to-number", ["get", "ss"], -1];
  const scoreExpr = k => (k === undefined ? st.score : k) === "s" ? SSX : (k === undefined ? st.score : k) === "b" ? ["max", FSX, SSX] : troutKinds.expr(k === undefined ? st.score : k) || FSX;
  let o = null, el = null, note = null, miles = null, timer = 0, applied = "", have = [], hasFlow = false;

  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const ACCESS = {public: "Public access", all: "All public land"};
  let openIds = [], asked = false;                       // the reaches the state lists as open (none: no such list here, or not read yet)
  const canFish = p => p.ld !== "c" && (st.access === "all" ? p.ld === "o" : p.ld === "o" || p.ld === "h" || !!p.lo);
  const accessExpr = () => { const ld = ["coalesce", ["get", "ld"], ""];
    return st.access === "all" ? ["==", ld, "o"] : ["all", ["!=", ld, "c"], ["any", ["==", ld, "o"], ["==", ld, "h"], ...(openIds.length ? [["match", ["id"], openIds, true, false]] : [])]]; };
  // the state's list, read when it is first asked for; then the map is filtered again
  function readList() {
    if (st.access !== "public" || asked || !o.openList) return;
    asked = true;
    o.openList().then(ids => { openIds = ids; applied = ""; apply(); }, () => { asked = false; });
  }
  const TYPES = {limestone: ["L", "Limestone"], spring: ["S", "Spring creek"], tailwater: ["T", "Tailwater"], freestone: ["F", "Freestone"]};
  let typeOf = null, typeIds = {};                       // each reach's letter (null: not read yet, "": none on this map); per type its ids
  const isType = c => (c || "").toUpperCase() === TYPES[st.type][0];
  // the reaches of the chosen type by their ids, or all but the others where those are fewer
  function typeExpr() {
    if (!typeOf) return ["all"];
    const x = typeIds[st.type] || (typeIds[st.type] = (() => { const yes = [], no = []; [...typeOf].forEach((c, i) => (isType(c) ? yes : no).push(i));
      return !yes.length ? ["boolean", false] : !no.length ? ["all"] : yes.length <= no.length ? ["match", ["id"], yes, true, false] : ["match", ["id"], no, false, true]; })());
    return x;
  }
  function readTypes() {
    if (!o.types) { st.type = ""; return; }
    o.types().then(t => {
      typeOf = t || "";
      const have = Object.entries(TYPES).filter(([, [c]]) => typeOf.includes(c) || typeOf.includes(c.toLowerCase())), row = el.querySelector(".sfr[data-k=type]");
      if (!have.some(([k]) => k === st.type)) st.type = "";
      row.hidden = have.length < 2;
      row.querySelector(".sfc").innerHTML = `<button type="button" data-t="">Any</button>` + have.map(([k, [, w]]) => `<button type="button" data-t="${k}">${w}</button>`).join("");
      row.querySelectorAll("button").forEach(b => b.addEventListener("click", () => set({type: b.dataset.t}, true)));
      applied = ""; if (on()) apply(); else render();
    }, () => {});
  }
  const on = () => !!(st.type || st.fish || st.access || st.drive || st.sqmi || st.sqmax || st.cfs || st.cfsmax || st.sp);
  // a reach has the chosen species: a record on the reach names it (the capital), or, unless "recorded here only", a
  // designation does (small) or a record reported nearby along like water does (06_map.py's "spn", spread.py)
  const recorded = (p, k) => (p.sp || "").includes(SPC[k]);
  const nearby = (p, k) => (p.spn || "").split(",").some(t => t.split(":")[0] === SPC[k]);
  const hasSp = (p, k) => recorded(p, k) || (p.sp || "").includes(SPC[k].toLowerCase()) || nearby(p, k);
  // ... a kind: its id in capitals (a record) or small (a designation) in "ssp"
  const recKd = (p, d) => (p.ssp || "").includes("," + d.toUpperCase());
  const hasKd = (p, d) => recKd(p, d) || (p.ssp || "").includes("," + d + ",");
  // the choice (a species, or a kind of it): a record names it, or (unless "recorded only") a designation does
  const recSel = p => st.kd ? recKd(p, st.kd) : recorded(p, st.sp);
  const hasSel = p => st.kd ? hasKd(p, st.kd) : hasSp(p, st.sp);
  const selName = () => st.kd ? `${SPN[st.sp]}: ${KINDS[st.kd][1]}` : SPN[st.sp];
  // the lakes with the chosen species (all of them, or those a record names it in, as "recorded only" is set)
  let lakeSp = {}, streamSp = new Set(), streamKd = new Set(), kindsHere = new Set();   // (the streams' own, and all here)
  const lakeKey = () => st.kd || SPC[st.sp];
  const lakeN = () => (st.sp && lakeSp[lakeKey()] ? lakeSp[lakeKey()][st.rec ? 1 : 0] : 0) || 0;
  const lakesWord = n => `${n.toLocaleString("en-US")} lake${n === 1 ? "" : "s"}`;
  // A reach passes "at least t sq mi" when its popup shows t or more, and "at most t sq mi" when it shows t or less: the
  // popups round to 0.01 sq mi under 1, to 0.1 from 1 and to 1 from 100 (map3d.html: SQMI), so the
  // least drainage kept is half a rounding step below t, and the most half a step above it
  const minKm2 = t => t ? (t - (t <= 1 ? 0.005 : 0.05)) * KM2 : 0;
  const maxKm2 = t => (t + (t < 1 ? 0.005 : t < 100 ? 0.05 : 0.5)) * KM2;
  // the flow: the popups show it as 06_map.py rounds it (whole cfs from 10, tenths from 1, hundredths under 1), so the
  // reach's q is compared as it is; one with no flow figure passes no flow limit
  const hasQ = p => p.q !== undefined && p.q !== null;
  const pass = p => (!st.fish || (scoreOf(p) !== null && scoreOf(p) >= st.fish)) && (!st.access || canFish(p)) && (!st.drive || p.dm <= st.drive) && (!st.sqmi || (p.a || 0) >= minKm2(st.sqmi)) &&
                    (!st.sqmax || (p.a || 0) < maxKm2(st.sqmax)) &&
                    (!st.cfs || (hasQ(p) && p.q >= st.cfs)) && (!st.cfsmax || (hasQ(p) && p.q <= st.cfsmax)) &&
                    (!st.type || !typeOf || isType(p.ty)) && (!st.sp || (st.rec ? recSel(p) : hasSel(p)));
  // (a number keeps its unit on its line: \u00a0, a space no line breaks at)
  const rangeWords = k => { const R = RANGES[k], a = st[R.lo], b = st[R.hi], u = "\u00a0" + R.unit.replace(" ", "\u00a0");
    return a && b ? `${a}–${b}${u}` : a ? `${a}+${u}` : b ? `up to ${b}${u}` : ""; };
  const sizeWords = () => rangeWords("sqmi");
  const spWords = () => st.sp ? selName() + (st.rec ? " (recorded)" : "") : "";
  const words = () => [st.fish ? `${SCORES[st.score]} ${st.fish}+` : "", st.access ? ACCESS[st.access].toLowerCase() : "", st.drive ? `drive up to ${hm(st.drive)}` : "", sizeWords() && `drainage ${sizeWords()}`,
                        rangeWords("cfs") && `mean flow ${rangeWords("cfs")}`, st.type ? TYPES[st.type][1].toLowerCase() : "", spWords()]
    .filter(Boolean).join(", ");
  // a two-thumb slider's thumbs as places on its track: the least (0: none) and the most (its TOP: none)
  const places = k => { const R = RANGES[k];
    return [R.steps.indexOf(st[R.lo]), st[R.hi] ? R.steps.indexOf(st[R.hi]) : TOP(k)]; };
  const at = (i, max) => `calc(${THUMB / 2}px + (100% - ${THUMB}px) * ${i / max})`;      // a place on a slider's track

  // "#view&on=..&fish=60&sqmi=5-25&cfs=3-15&trout=brook-recorded" -> the filter. A value off the sliders' steps takes the step
  // that shows more: a least the step at or under it, a most the step at or over it (none past 100); a most not over the
  // least is left out; a species this map has no stream with is left out too (init)
  function parse(hash) {
    const r = Object.assign({}, NONE);
    String(hash || "").replace(/^#/, "").split("&").slice(1).forEach(p => {
      const i = p.indexOf("="), k = p.slice(0, i), v = p.slice(i + 1);
      if (k === "score") r.score = {stocked: "s", best: "b", native: "n", bigger: "g", brook: "kb", brown: "kn", rainbow: "kr", cutthroat: "kc"}[v] || "";
      else if (k === "fish") {
        const f = parseFloat(v);
        if (f > 0) r.fish = Math.min(FISH[1], Math.floor(f / FISH[2]) * FISH[2]);
      } else if (k === "type") r.type = TYPES[v] ? v : "";
      else if (k === "access") r.access = ACCESS[v] ? v : "";
      else if (k === "drive") {
        const d = parseFloat(v);
        if (d > 0) r.drive = DRIVES.find(s => s >= d) || 0;
      } else if (RANGES[k]) {
        const R = RANGES[k], [lo, hi] = v.split("-").map(x => parseFloat(x));
        if (lo > 0) r[R.lo] = R.steps.filter(s => s <= lo).pop();
        if (hi > 0) r[R.hi] = R.steps.find(s => s >= hi) || 0;
      } else if (k === "trout") {
        let w = v;
        try { w = decodeURIComponent(v); } catch (_) {}      // a broken %-escape: the value as it is
        const [sel, how] = w.toLowerCase().split("-"), [sp, kd] = sel.split(".");   // "cutthroat.snc-recorded"
        if (SPC[sp]) { r.sp = sp; r.rec = how === "recorded"; if (KINDS[kd] && KINDS[kd][0] === sp) r.kd = kd; }
      }
    });
    Object.values(RANGES).forEach(R => { if (r[R.hi] && r[R.hi] <= r[R.lo]) r[R.hi] = 0; });
    return r;
  }

  // the miles of the streams the filter keeps, of all of them, and of those kept a record names the chosen species on
  // (each reach's length worked out once, when first needed: a fresh, unfiltered open never does it)
  function count() {
    const F = o.features || [];
    if (!miles || miles.length !== F.length) miles = F.map(f => {
      if (f.mi != null) return f.mi;      // index.js (tiles.py): the same sum, worked out at build
      const g = f.geometry || {}, parts = g.type === "MultiLineString" ? g.coordinates : g.type === "LineString" ? [g.coordinates] : [];
      let s = 0;
      parts.forEach(c => { for (let i = 1; i < c.length; i++) {
        const k = Math.cos((c[i - 1][1] + c[i][1]) * Math.PI / 360);
        s += Math.hypot((c[i][0] - c[i - 1][0]) * 69.172 * k, (c[i][1] - c[i - 1][1]) * 68.703);
      } });
      return s;
    });
    let all = 0, kept = 0, rec = 0;
    F.forEach((f, i) => {
      all += miles[i];
      if (pass(f.properties)) { kept += miles[i]; if (st.sp && recSel(f.properties)) rec += miles[i]; }
    });
    return [kept, all, rec];
  }
  const mi = v => !v ? "0" : v >= 10 ? Math.round(v).toLocaleString("en-US") : v.toFixed(1);

  // the sliders, their values and ticks, the line under them, and the note by the panel
  function render() {
    if (!el) return;
    const fr = el.querySelector(".sfr[data-k=fish]"), fi = fr.querySelector("input"), fv = fr.querySelector(".sfv");
    const fl = fr.querySelector(".sfl span");          // its name: the score the key's toggle chose (wild, stocked, best)
    if (fl) fl.textContent = SCORES[st.score][0].toUpperCase() + SCORES[st.score].slice(1);
    if (+fi.value !== st.fish) fi.value = st.fish;
    fi.style.setProperty("--p", at(st.fish, FISH[1]));
    // (while the map shows today's scores: the filter goes by the usual one, and says so)
    fv.textContent = st.fish ? `at least ${st.fish}${window.troutToday && troutToday.on() ? ", usual score" : ""}` : "any";
    fv.classList.toggle("any", !st.fish);
    fi.setAttribute("aria-valuetext", fv.textContent);
    fr.querySelectorAll(".sft button").forEach(t => t.classList.toggle("on", +t.dataset.i === st.fish));
    const ar = el.querySelector(".sfr[data-k=access]");
    if (ar) {
      ar.querySelectorAll("button").forEach(t => t.setAttribute("aria-pressed", String(t.dataset.a === st.access)));
      const av = ar.querySelector(".sfv");
      av.textContent = {"": "any", public: "at least part public", all: "all public land"}[st.access];
      av.classList.toggle("any", !st.access);
      ar.querySelector(".sfq").hidden = !st.access;
    }
    const tr = el.querySelector(".sfr[data-k=type]"), tv = tr.querySelector(".sfv");
    tr.querySelectorAll("button").forEach(t => t.setAttribute("aria-pressed", String(t.dataset.t === st.type)));
    tv.textContent = st.type ? TYPES[st.type][1] : "any";
    tv.classList.toggle("any", !st.type);
    tr.querySelector(".sfq").hidden = !st.type;
    const er = el.querySelector(".sfr[data-k=drive]");
    if (er) {
      const di = er.querySelector("input"), dv = er.querySelector(".sfv"), T = DRIVES.length, i = st.drive ? DRIVES.indexOf(st.drive) : T;
      if (+di.value !== i) di.value = i;
      di.style.setProperty("--p", at(i, T));
      dv.textContent = st.drive ? `up to ${hm(st.drive)}` : "any";
      dv.classList.toggle("any", !st.drive);
      di.setAttribute("aria-valuetext", dv.textContent);
      er.querySelectorAll(".sft button").forEach(t => t.classList.toggle("on", +t.dataset.i === i));
    }
    // the drainage and the mean flow: each its two thumbs, the track blue between them
    Object.entries(RANGES).forEach(([k, R]) => {
      const dr = el.querySelector(`.sfr[data-k=${k}]`);
      if (!dr) return;
      const [a, b] = places(k), [lo, hi] = dr.querySelectorAll("input"), A = st[R.lo], B = st[R.hi], u = R.unit;
      if (+lo.value !== a) lo.value = a;
      if (+hi.value !== b) hi.value = b;
      const w = dr.querySelector(".sfw"), dv = dr.querySelector(".sfv");
      w.style.setProperty("--p1", at(a, TOP(k)));
      w.style.setProperty("--p2", at(b, TOP(k)));
      dv.textContent = A && B ? `${A} to ${B} ${u}` : A ? `at least ${A} ${u}` : B ? `at most ${B} ${u}` : "any";
      dv.classList.toggle("any", !A && !B);
      lo.setAttribute("aria-valuetext", A ? `at least ${A} ${u}` : "any");
      hi.setAttribute("aria-valuetext", B ? `at most ${B} ${u}` : "any");
      dr.querySelectorAll(".sft button").forEach(t => t.classList.toggle("on", +t.dataset.i === a || +t.dataset.i === b));
      const nq = dr.querySelector(".sfq");          // the flow: streams with no estimate are left out while it limits
      if (nq) nq.hidden = !(A || B);
    });
    // the species: its buttons, "recorded only" (while one is chosen) and what the two words mean
    const sr = el.querySelector(".sfr[data-k=sp]");
    if (sr) {
      sr.querySelectorAll("button[data-s]").forEach(t => t.setAttribute("aria-pressed", String(t.dataset.s === st.sp)));
      sr.querySelectorAll(".sfk").forEach(k => { k.hidden = k.dataset.for !== st.sp; });      // the chosen one's kinds
      sr.querySelectorAll("button[data-kd]").forEach(t => t.setAttribute("aria-pressed", String(t.dataset.kd === st.kd)));
      const sv = sr.querySelector(".sfv");
      sv.textContent = st.sp ? selName() + (st.rec ? ", recorded here" : "") : "any";
      sv.classList.toggle("any", !st.sp);
      sr.querySelector(".sfrec").hidden = !st.sp;
      sr.querySelector(".sfrec input").checked = st.rec;
    }
    el.querySelector(".sfclr").hidden = !on();
    const n = el.querySelector(".sfn");
    if (!on()) { n.textContent = "All streams shown"; note.hidden = true; return; }
    const [kept, all, rec] = count(), nl = lakeN(), nm = st.sp ? esc(selName()) : "";
    // the page's per-reach table (index.js) not here yet: no miles to count, so none are said (not "0 of 0 mi")
    if (!all) {
      n.textContent = "Counting the miles of streams…";
      note.querySelector(".sfnt").innerHTML = `<b>Streams filtered:</b> ${esc(words())}`;
      note.hidden = false;
      return;
    }
    n.innerHTML = `Showing <b>${mi(kept)}</b> of ${mi(all)} mi of streams` +
      (st.sp && !(st.kd ? streamKd.has(st.kd) : streamSp.has(SPC[st.sp])) ? `<br>no stream here names ${nm}` :
       st.sp && !st.rec && kept ? `<br>${nm}: recorded here on ${mi(rec)} mi, reported nearby or designated on ${mi(Math.max(0, kept - rec))}` :
       st.sp && st.rec && !kept ? `<br>no record names ${nm} on these streams` : "") +
      (nl ? `<br>${nm}${st.rec ? " recorded" : ""} in <b>${lakesWord(nl)}</b>; the other lakes dimmed` : "") +
      (o.rest && o.rest() ? `<br>Thin blue-gray lines: the rest of these creeks` : "");
    note.querySelector(".sfnt").innerHTML = `<b>Streams filtered:</b> ${esc(words())}<br><span>${mi(kept)} of ${mi(all)} mi shown` +
      (nl ? ` · ${lakesWord(nl)}` : "") + `</span>`;
    note.hidden = false;
  }
  // hide and show the streams (the page's own way), then tell the page (its links to the other map: "streamfilter")
  function apply() {
    clearTimeout(timer); timer = 0;
    readList();
    const key = [st.type, st.fish, st.access, st.drive, st.sqmi, st.sqmax, st.cfs, st.cfsmax, st.sp, st.kd, st.rec, st.score].join("|");
    if (key !== applied) { applied = key; o.apply(on() ? pass : null); }
    render();
    document.dispatchEvent(new CustomEvent("streamfilter", {detail: Object.assign({}, st)}));
  }
  const clear = () => { Object.assign(st, NONE, {score: st.score}); apply(); };      // (the score chosen stays)
  function set(change, now) {
    Object.assign(st, change);
    render();
    clearTimeout(timer);
    if (now) apply(); else timer = setTimeout(apply, 160);   // while a slider moves, once it rests a moment
  }

  // init({features, section, note, open, apply}): features = the drawn reaches (GeoJSON, for the miles); section = the
  // panel element the sliders go at the top of; note = an element to fill with the note (the page puts it by the panel);
  // open() = show the panel; apply(pass) = hide every stream for which pass(properties) is false (pass null: show all);
  // drive = the longest drive on the map (minutes; none: no drive slider), from = the town the drives start in
  // rest() = are the parts of those creeks that it leaves out drawn as thin blue-gray lines
  // access = the land letters the reaches carry (none: no public access filter), openList() = a promise of the ids of the reaches
  // the state lists as open, each marked in features (lo: 1)
  // types() = a promise of each reach's stream type letter, each marked in features (ty)
  // lakeSpecies = the lakes' species counts (maplakes.py's lake_species: {letter: [lakes, lakes a record names it in]})
  document.addEventListener("today-scores", () => render());
  function init(opts) {
    o = opts;
    DRIVES = DRIVES.filter(m => m < (o.drive || 0));                     // (none: no drive times here, no slider)
    Object.assign(st, parse(location.hash));
    if (!(o.access || []).length) st.access = "";
    // the species some stream on this map has (a record, a designation or a nearby report naming it): only those are offered, and one in
    // the link that none has is left out
    const seen = new Set();
    (o.features || []).forEach(f => { const q = f.properties || {};
      for (const ch of q.sp || "") if (/[A-Za-z]/.test(ch)) seen.add(ch.toUpperCase());
      String(q.spn || "").split(",").forEach(t => { if (t) seen.add(t.split(":")[0]); }); });   // ... or reported nearby
    streamSp = new Set(seen);
    lakeSp = o.lakeSpecies || {};                      // the species the lakes name count as well (maplakes.py)
    Object.keys(lakeSp).forEach(c => seen.add(c));
    have = SPECIES.filter(([, c]) => seen.has(c)).map(([k]) => k);
    if (!have.includes(st.sp)) { st.sp = ""; st.rec = false; }
    // the kinds the streams name ("ssp") and the lakes (lakeSpecies' three-letter keys): a choice only for those
    (o.features || []).forEach(f => String((f.properties || {}).ssp || "").split(",").forEach(t => {
      const d = t.replace(/\d/g, "").toLowerCase();
      if (KINDS[d]) streamKd.add(d);
    }));
    kindsHere = new Set([...streamKd, ...Object.keys(lakeSp).filter(k => KINDS[k])]);
    if (!kindsHere.has(st.kd) || !st.sp) st.kd = "";
    hasFlow = (o.features || []).some(f => hasQ(f.properties || {}));
    if (!hasFlow) { st.cfs = st.cfsmax = 0; }
    el = document.createElement("div");
    el.className = "sf";
    const ticks = (vals, max, lab) => vals.map(i => `<button type="button" data-i="${i}" tabindex="-1" style="left:` +
      `${at(i, max)}">${lab(i)}</button>`).join("");
    const head = name => `<div class="sfl"><span>${name}</span><b class="sfv"></b></div>`;
    // a two-thumb slider: one track, the least and the most shown ("any" at either end: no limit that way)
    const range = (k, extra) => { const R = RANGES[k], T = TOP(k);
      return `<div class="sfr" data-k="${k}">${head(R.name)}<div class="sfw">` +
        `<input type="range" class="lo" min="0" max="${T}" step="1" value="0" aria-label="${R.name}: the least shown">` +
        `<input type="range" class="hi" min="0" max="${T}" step="1" value="${T}" aria-label="${R.name}: the most shown">` +
        `</div><div class="sft">${ticks([...R.steps.keys(), T], T, i => i % T ? String(R.steps[i]).replace(/^0\./, ".") : "any")}` +
        `</div>${extra || ""}</div>`; };
    el.innerHTML = `<div class="sfh"><span>Filter streams</span><button type="button" class="sfclr" hidden>Show all</button></div>` +
      `<div class="sfr" data-k="fish">${head("Fish score")}<input type="range" min="0" max="${FISH[1]}" step="${FISH[2]}" ` +
      `value="0" aria-label="Fish score: the least shown"><div class="sft">${ticks([0, 25, 50, 75, 100], FISH[1],
        i => i ? i : "any")}</div></div>` +
      // who may fish it: public land on the banks, or a state's list
      ((o.access || []).length ? `<div class="sfr" data-k="access">${head("Who may fish")}<div class="sfc" role="group" aria-label="Who may fish"><button type="button" data-a="">Any</button>` +
        Object.entries(ACCESS).map(([k, w]) => `<button type="button" data-a="${k}">${w}</button>`).join("") + `</div><div class="sfq" hidden>By public land on the banks` +
        `${o.openList ? " and the state's list of open water" : ""}. Creeks with no land record are left out. Posted signs win.</div></div>` : "") +
      // the drive time
      (DRIVES.length ? `<div class="sfr" data-k="drive">${head("Drive" + (o.from ? ` from ${esc(o.from)}` : " time"))}<input type="range" ` +
        `class="upto" min="0" max="${DRIVES.length}" step="1" value="${DRIVES.length}" aria-label="Drive time: the longest shown">` +
        `<div class="sft">${ticks([...DRIVES.keys(), DRIVES.length], DRIVES.length, i => i < DRIVES.length ? hm(DRIVES[i]).replace(/\u00a0min/, "") : "any")}</div></div>` : "") +
      range("sqmi") +
      // the mean annual flow, where the reaches carry it
      (hasFlow ? range("cfs", `<div class="sfq" hidden>Streams with no flow figure are left out</div>`) : "") +
      // the stream type, its buttons once facts.js is read (readTypes)
      `<div class="sfr" data-k="type" hidden>${head("Stream type")}<div class="sfc" role="group" aria-label="Stream type"></div>` +
      `<div class="sfq" hidden>With those that are probably one. Creeks whose type isn't known are left out</div></div>` +
      // the species: "Any", then a row per group (Trout, Char, Salmon, Grayling, whitefish) with a button for each
      // species this map's streams or lakes have, and "recorded only" while one is chosen
      (have.length ? `<div class="sfr" data-k="sp">${head("Species")}<div class="sfc" role="group" ` +
        `aria-label="Species"><button type="button" data-s="">Any</button></div>` +
        GROUPS.map((gname, gi) => { const ks = have.filter(k => SPECIES.find(y => y[0] === k)[4] === gi);
          return ks.length ? `<div class="sfg"><span>${gname}</span><div class="sfc" role="group" aria-label="${gname}">` +
            ks.map(k => `<button type="button" data-s="${k}">${SPECIES.find(y => y[0] === k)[3]}</button>`).join("") +
            `</div></div>` +
            // under the group, for each of its species with kinds here, the row of them (shown while it is chosen)
            ks.map(k => { const kd = Object.keys(KINDS).filter(d => KINDS[d][0] === k && kindsHere.has(d));
              return kd.length ? `<div class="sfk" data-for="${k}" hidden><div class="sfkt">Which ${esc(SPN[k])}</div>` +
                `<div class="sfc" role="group" aria-label="Which ${esc(SPN[k])}"><button type="button" data-kd="">Any</button>` +
                kd.map(d => `<button type="button" data-kd="${d}" title="${esc(KINDS[d][2])}">${esc(KINDS[d][1][0].toUpperCase() +
                  KINDS[d][1].slice(1))}</button>`).join("") + `</div></div>` : ""; }).join("") : ""; }).join("") +
        `<label class="sfrec" hidden><input type="checkbox"><span>Recorded here only<small>a survey, a stocking, a ` +
        `sighting names it on this water, not only nearby along the same water, a designated ` +
        `water or an agency's list of a lake's fish</small></span></label></div>` : "") +
      `<div class="sfn"></div>`;
    o.section.insertBefore(el, o.section.firstChild);
    // the sliders with one thumb (the fish score, the drive): v = the slider's value, val(v) = what it sets
    const one = (k, val) => {
    const fr = el.querySelector(`.sfr[data-k=${k}]`), fi = fr && fr.querySelector("input");
    if (!fr) return;
    const [max, step] = [+fi.max, +fi.step];
    fi.addEventListener("input", () => set(val(+fi.value), false));
    fi.addEventListener("change", () => set(val(+fi.value), true));
    fr.querySelectorAll(".sft button").forEach(t => t.addEventListener("click", () => set(val(+t.dataset.i), true)));
    // a tap on its track puts the thumb there (iOS Safari moves a slider's thumb only when it is dragged: the UI review,
    // 2026-12-01): a touch or click that ends within a few px of where it began; a drag is the slider's own
    let tap = null;
    fi.addEventListener("pointerdown", e => { tap = {x: e.clientX, y: e.clientY}; });
    fi.addEventListener("pointercancel", () => { tap = null; });
    fi.addEventListener("pointerup", e => {
      const t = tap; tap = null;
      if (!t || Math.hypot(e.clientX - t.x, e.clientY - t.y) > 6) return;
      const r = fi.getBoundingClientRect(), f = Math.max(0, Math.min(1, (e.clientX - r.left - THUMB / 2) / Math.max(1, r.width - THUMB)));
      set(val(Math.round(f * max / step) * step), true);
    });
    };
    one("fish", v => ({fish: v}));
    one("drive", i => ({drive: DRIVES[i] || 0}));
    el.querySelectorAll("button[data-a]").forEach(t => t.addEventListener("click", () => set({access: t.dataset.a}, true)));

    // each two-thumb slider's thumbs (0 the least, 1 the most): each stops a place short of the other
    Object.keys(RANGES).forEach(k => {
      const R = RANGES[k], dr = el.querySelector(`.sfr[data-k=${k}]`);
      if (!dr) return;
      const w = dr.querySelector(".sfw"), [lo, hi] = w.querySelectorAll("input"), T = TOP(k);
      const put = (which, i, now) => {
        const [a, b] = places(k), j = which ? Math.max(i, a + 1) : Math.min(i, b - 1);
        set(which ? {[R.hi]: j >= T ? 0 : R.steps[j]} : {[R.lo]: R.steps[j]}, now);
      };
      const nearer = f => { const [a, b] = places(k); return f <= a ? 0 : f >= b ? 1 : f - a <= b - f ? 0 : 1; };
      [lo, hi].forEach((inp, which) => ["input", "change"].forEach(ev =>      // keys and screen readers
        inp.addEventListener(ev, () => put(which, +inp.value, ev === "change"))));
      dr.querySelectorAll(".sft button").forEach(t => t.addEventListener("click", () => {
        const i = +t.dataset.i;
        put(nearer(i), i, true);
      }));
      // A finger or the mouse on the track moves the nearer thumb (the inputs under it take no pointer, only keys and
      // screen readers): a tap puts it there, a drag that starts sideways carries it, and one that starts up or down is
      // the panel's to scroll (touch-action: pan-y: the browser then cancels the pointer here; where it doesn't, the
      // slider leaves that finger alone all the same)
      let drag = null;
      const placeAt = x => { const r = w.getBoundingClientRect();
        return Math.max(0, Math.min(T, (x - r.left - THUMB / 2) / Math.max(1, r.width - THUMB) * T)); };
      w.addEventListener("pointerdown", e => {
        if (drag || (e.pointerType === "mouse" && e.button !== 0)) return;
        const f = placeAt(e.clientX);
        drag = {id: e.pointerId, x: e.clientX, y: e.clientY, which: nearer(f), moved: e.pointerType === "mouse", swipe: false};
        try { w.setPointerCapture(e.pointerId); } catch (_) {}
        if (drag.moved) { e.preventDefault(); put(drag.which, Math.round(f), false); }
    });
    w.addEventListener("pointermove", e => {
      if (!drag || e.pointerId !== drag.id || drag.swipe) return;
      if (!drag.moved) {
        const dx = Math.abs(e.clientX - drag.x), dy = Math.abs(e.clientY - drag.y);
        if (dx < 4 && dy < 4) return;
        if (dy > dx) { drag.swipe = true; return; }  // up or down: a scroll, not the slider's
        drag.moved = true;
      }
      put(drag.which, Math.round(placeAt(e.clientX)), false);
    });
    const end = e => {
      if (!drag || e.pointerId !== drag.id) return;
      const d = drag;
      drag = null;
      if (e.type === "pointerup" && !d.swipe) put(d.which, Math.round(placeAt(e.clientX)), true);
      else if (d.moved) apply();                   // taken away midway (a scroll, a lost capture): it stays where it got to
    };
    ["pointerup", "pointercancel", "lostpointercapture"].forEach(ev => w.addEventListener(ev, end));
    });

    const sr = el.querySelector(".sfr[data-k=sp]");
    if (sr) {
      sr.querySelectorAll("button[data-s]").forEach(t => t.addEventListener("click", () =>
        set(t.dataset.s ? {sp: t.dataset.s, kd: ""} : {sp: "", kd: "", rec: false}, true)));
      sr.querySelectorAll("button[data-kd]").forEach(t => t.addEventListener("click", () => set({kd: t.dataset.kd}, true)));
      sr.querySelector(".sfrec input").addEventListener("change", e => set({rec: e.target.checked}, true));
    }

    el.querySelector(".sfclr").addEventListener("click", clear);
    note = o.note;
    note.classList.add("sfnote");
    note.hidden = true;
    note.innerHTML = `<span class="sfnt" role="button" tabindex="0" title="Change the filter"></span>` +
      `<button type="button" class="sfx" title="Show all streams" aria-label="Show all streams">×</button>`;
    note.querySelector(".sfx").addEventListener("click", e => { e.stopPropagation(); clear(); });
    const nt = note.querySelector(".sfnt");
    nt.addEventListener("click", () => o.open && o.open());
    nt.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); nt.click(); } });
    if (on()) apply(); else render();
    readTypes();
  }

  if (typeof document !== "undefined" && !document.getElementById("sf-style")) {
    const s = document.createElement("style");
    s.id = "sf-style";
    const T = THUMB, track = "height:6px;border-radius:3px;background:linear-gradient(to right,#ced4da 0,#ced4da var(--p)," +
      "#1864ab var(--p),#1864ab 100%)";
    const track2 = "background:linear-gradient(to right,#ced4da 0,#ced4da var(--p1),#1864ab var(--p1),#1864ab var(--p2)," +
      "#ced4da var(--p2),#ced4da 100%)";
    const thumb = `box-sizing:border-box;width:${T}px;height:${T}px;border-radius:50%;background:#fff;border:2px solid #1864ab;` +
      "box-shadow:0 1px 3px rgba(0,0,0,.3)";
    s.textContent =
      // the sliders: a thumb a fingertip can take, on a track blue where the streams are kept
      ".sf{min-width:212px;margin:0 0 8px;padding:0 0 6px;border-bottom:1px solid #e9ecef;font-size:12px;line-height:1.35}" +
      ".sf .sfh{display:flex;justify-content:space-between;align-items:center;min-height:24px;font-weight:600;font-size:11px;" +
      "color:#495057;text-transform:uppercase;letter-spacing:.06em}" +
      ".sf .sfclr{position:relative;border:0;background:none;padding:3px 0 3px 10px;font:inherit;font-size:12px;" +
      "font-weight:400;letter-spacing:0;text-transform:none;color:#1864ab;cursor:pointer}" +
      ".sf .sfclr::after{content:'';position:absolute;inset:-8px -8px -8px -4px}.sf .sfclr[hidden]{display:none}" +
      ".sf .sfr{margin-top:4px}.sf .sfl{display:flex;justify-content:space-between;align-items:baseline;gap:8px}" +
      ".sf .sfv{font-weight:600;color:#1864ab}.sf .sfv.any{font-weight:400;color:#7a828c}" +
      `.sf input[type=range]{-webkit-appearance:none;appearance:none;display:block;width:100%;height:${T + 8}px;` +
      `margin:0;padding:0;background:transparent;cursor:pointer;--p:${T / 2}px}` +
      `.sf input[type=range]::-webkit-slider-runnable-track{${track}}` +
      `.sf input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;${thumb};margin-top:${3 - T / 2}px}` +
      `.sf input[type=range]::-moz-range-track{${track}}.sf input[type=range]::-moz-range-thumb{${thumb}}` +
      // the drive: what is kept is under the thumb's place, not past it
      `.sf input.upto::-webkit-slider-runnable-track{${track.replace(/#ced4da/g, "#x").replace(/#1864ab/g, "#ced4da").replace(/#x/g, "#1864ab")}}` +
      `.sf input.upto::-moz-range-track{${track.replace(/#ced4da/g, "#x").replace(/#1864ab/g, "#ced4da").replace(/#x/g, "#1864ab")}}` +
      ".sf .sfr[hidden]{display:none}" +
      ".sf input[type=range]:focus{outline:none}" +
      ".sf input[type=range]:focus-visible::-webkit-slider-thumb{outline:2px solid #74c0fc;outline-offset:1px}" +
      // the drainage's two thumbs: two sliders laid on one track, blue between them, the track taking the pointer (init)
      `.sf .sfw{position:relative;height:${T + 8}px;--p1:${T / 2}px;--p2:calc(100% - ${T / 2}px);cursor:pointer;` +
      "touch-action:pan-y;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none;" +
      "-webkit-tap-highlight-color:transparent}" +
      ".sf .sfw input[type=range]{position:absolute;left:0;top:0;pointer-events:none}" +
      `.sf .sfw .lo::-webkit-slider-runnable-track{${track2}}.sf .sfw .lo::-moz-range-track{${track2}}` +
      ".sf .sfw .hi::-webkit-slider-runnable-track{background:none}.sf .sfw .hi::-moz-range-track{background:none}" +
      ".sf .sft{position:relative;height:18px;margin-top:-4px}" +
      ".sf .sft button{position:absolute;top:0;transform:translateX(-50%);border:0;background:none;padding:1px 3px;" +
      "font:inherit;font-size:10.5px;line-height:15px;color:#7a828c;cursor:pointer;white-space:nowrap}" +
      ".sf .sft button.on{color:#1864ab;font-weight:600}" +
      ".sf .sfn{margin-top:2px;color:#7a828c}.sf .sfn b{color:#1d1d1f}" +
      ".sf .sfq{margin-top:-2px;font-size:10.5px;color:#7a828c}.sf .sfq[hidden]{display:none}" +
      // the species: buttons a fingertip can take, the chosen one filled; "recorded only" a box with its words
      ".sf .sfc{display:flex;flex-wrap:wrap;gap:5px;margin:4px 0 2px}" +
      ".sf .sfc button{min-height:32px;padding:0 11px;border:1px solid #ced4da;border-radius:16px;background:#fff;" +
      "font:inherit;font-size:12px;color:#343a40;cursor:pointer;-webkit-tap-highlight-color:transparent}" +
      ".sf .sfg{display:flex;gap:6px;align-items:flex-start;margin-top:3px}" +
      ".sf .sfg>span{flex:none;width:62px;padding-top:7px;font-size:11px;color:#7a828c}.sf .sfg .sfc{margin:0}" +
      // a chosen species' kinds: a pale box under its row, its buttons a little smaller
      ".sf .sfk{margin:5px 0 2px;padding:5px 7px 7px;background:#f1f6fc;border-radius:10px}.sf .sfk[hidden]{display:none}" +
      ".sf .sfkt{font-size:10.5px;color:#56606b;margin-bottom:3px}.sf .sfk .sfc{margin:0}" +
      ".sf .sfk .sfc button{min-height:30px;font-size:11.5px}" +
      ".sf .sfk .sfc button[aria-pressed=true]{background:#4c8fd0;border-color:#4c8fd0}" +
      ".sf .sfc button[aria-pressed=true]{background:#1864ab;border-color:#1864ab;color:#fff;font-weight:600}" +
      ".sf .sfrec{display:flex;align-items:flex-start;gap:7px;padding:5px 0 1px;cursor:pointer}.sf .sfrec[hidden]{display:none}" +
      ".sf .sfrec input{flex:none;width:18px;height:18px;margin:0;accent-color:#1864ab}" +
      ".sf .sfrec small{display:block;font-size:10.5px;color:#7a828c}" +
      // a popup's "Species" line: the species the filter has chosen in bold
      ".sfsp{font-weight:600}" +
      // the note: under the 2D map's layer button (hidden while its list is open: the list shows the same), at the head
      // of the 3D map's panel while it is folded
      ".sfnote{display:flex;align-items:center;gap:2px;max-width:240px;box-sizing:border-box;background:#e7f0fb;" +
      "border-radius:8px;box-shadow:0 1px 5px rgba(0,0,0,.25);padding:3px 2px 3px 9px;" +
      "font:12px/1.35 system-ui,-apple-system,sans-serif;color:#1d1d1f;text-align:left}" +
      ".sfnote[hidden]{display:none}.sfnote .sfnt{flex:1;cursor:pointer}.sfnote .sfnt span{color:#56606b}" +
      ".sfnote .sfx{flex:none;width:32px;height:32px;border:0;border-radius:6px;background:none;padding:0;" +
      "font:20px/32px system-ui,-apple-system,sans-serif;color:#495057;cursor:pointer}.sfnote .sfx:hover{background:#d0e2f7}" +
      ".panel>.sfnote{max-width:none;margin:7px -3px 0;box-shadow:none}.panel:not(.min)>.sfnote{display:none}";
    document.head.appendChild(s);
  }
  // a stream popup's "Species" line (map3d.html): for each species, "recorded <the latest year>" where
  // a trout record names it, "designated" where a designated water does, "expected in this area" for brook trout where only a
  // brook trout patch does ("" for a reach with none)
  function speciesRow(p) {
    const s = (p && p.sp) || "";
    const ks = (p && p.ssp) || "";
    // "reported nearby": the record (LBL.sprec) and how far along the water: "CT DEEP survey 2019, Kahn Brook, 4 mi
    // downstream"
    const rec = ((window.LBL || (window.MAP3D || {}).lbl || {}).sprec) || [];
    // "u": this reach lies upstream of the record (spread.py walks from the record), so the record is downstream of it
    const near = {}, on = {};      // "o": a record good to about half a mile whose square holds this creek alone (spread.py)
    String((p && p.spn) || "").split(",").filter(Boolean).forEach(t => {
      const [c, i, w] = t.split(":"), m = /^([ud])(\d+)$/.exec(w || "");
      (w && w[0] === "o" ? on : near)[c] = `${rec[+i] || "a record"}` + (m ? `, ${m[2]} mi ${m[1] === "u" ? "downstream" : "upstream"}` : "");
    });
    // a brook trout patch is no designation: an area where they are expected (brookpatches.py; its words are the first of "tr"
    // that speak of brook trout water only where no state's list does)
    const area = /(^| · )Brook trout expected in this area/.test((p && p.tr) || "");
    const how = (m, d, n, o) => [m ? (o ? "recorded on this creek (" + esc(o) + ")" : "recorded here" + (m[1] ? " " + m[1] : "")) : "", d === true ? "designated" : d || "",
                              !m && n ? "reported nearby (" + esc(n) + ")" : ""].filter(Boolean).join(", ");
    const parts = SPECIES.map(([k, c, name]) => {
      const m = s.match(new RegExp(c + "(\\d{4})?")), d = s.includes(c.toLowerCase()), n = near[c];
      if (!m && !d && !n) return "";
      // its kinds the reach names: "Snake River finespotted (O. clarkii behnkei), designated"
      const kd = Object.keys(KINDS).filter(x => KINDS[x][0] === k).map(x => {
        const km = ks.match(new RegExp("," + x.toUpperCase() + "(\\d{4})?,")), kdz = ks.includes("," + x + ",");
        return km || kdz ? `<span${x === st.kd ? ' class="sfsp"' : ""}>${esc(KINDS[x][1])}` +
          (KINDS[x][2] ? ` <i>(${esc(KINDS[x][2])})</i>` : "") + `, ${how(km, kdz)}</span>` : "";
      }).filter(Boolean);
      return `<span${k === st.sp && !st.kd ? ' class="sfsp"' : ""}>${name}: ${how(m, d && k === "brook" && area ? "expected in this area" : d, n, on[c])}</span>` +
        (kd.length ? ` (${kd.join("; ")})` : "");
    }).filter(Boolean);
    return parts.length ? `<tr><td>Species</td><td>${parts.join(" · ")}</td></tr>` : "";
  }
  // the species test as a MapLibre expression: the reach's "sp" holds the capital (recorded) or the small letter
  const spExpr = () => {
    if (st.kd) {                     // a kind: its id in capitals (a record) or small between commas (a designation)
      const v = ["coalesce", ["get", "ssp"], ""], c = "," + st.kd.toUpperCase();
      return st.rec ? ["in", c, v] : ["any", ["in", c, v], ["in", "," + st.kd + ",", v]];
    }
    const v = ["coalesce", ["get", "sp"], ""], c = SPC[st.sp], n = ["concat", ",", ["coalesce", ["get", "spn"], ""]];
    return st.rec ? ["in", c, v] : ["any", ["in", c, v], ["in", c.toLowerCase(), v], ["in", "," + c + ":", n]];
  };

  return {init, pass, parse, on, speciesRow, recount: render,
          speciesName: c => (SPECIES.find(x => x[1] === c) || [])[2] || "",      // a code letter's species ("B": brook trout)
          // the lakes (map3d.html): with no species chosen null (every lake as it is), else a MapLibre expression true for
          // a lake whose "sp" names it; lakePass the same test on a lake's properties
          lakeExpr: () => st.sp ? spExpr() : null,
          lakePass: p => !st.sp || (st.rec ? recSel(p || {}) : hasSel(p || {})),
          // "&fish=60&sqmi=5-25&cfs=3-15&trout=brook" for the link to the other map ("" unfiltered; "&sqmi=5" without a
          // most, "&sqmi=0-25" without a least, the same for "&cfs="; "&trout=brook-recorded": recorded only)
          part: () => (st.score ? "&score=" + ({s: "stocked", b: "best"}[st.score] || troutKinds.LINK[st.score]) : "") +
                      (st.fish ? "&fish=" + st.fish : "") + (st.access ? "&access=" + st.access : "") + (st.drive ? "&drive=" + st.drive : "") +
                      (st.sqmi || st.sqmax ? "&sqmi=" + st.sqmi + (st.sqmax ? "-" + st.sqmax : "") : "") +
                      (st.cfs || st.cfsmax ? "&cfs=" + st.cfs + (st.cfsmax ? "-" + st.cfsmax : "") : "") +
                      (st.type ? "&type=" + st.type : "") + (st.sp ? "&trout=" + st.sp + (st.kd ? "." + st.kd : "") + (st.rec ? "-recorded" : "") : ""),
          // the filter as a MapLibre expression (map3d.html): ["all"] unfiltered
          expr: () => ["all", ...(st.fish ? [[">=", scoreExpr(), st.fish]] : []),
                              ...(st.access ? [accessExpr()] : []),
                              ...(st.drive ? [["all", ["has", "dm"], ["<=", ["to-number", ["get", "dm"], 1e6], st.drive]]] : []),
                              ...(st.sqmi ? [[">=", ["to-number", ["get", "a"], 0], minKm2(st.sqmi)]] : []),
                              ...(st.sqmax ? [["<", ["to-number", ["get", "a"], 0], maxKm2(st.sqmax)]] : []),
                              ...(st.cfs ? [["all", ["has", "q"], [">=", ["to-number", ["get", "q"], -1], st.cfs]]] : []),
                              ...(st.cfsmax ? [["all", ["has", "q"], ["<=", ["to-number", ["get", "q"], 1e12], st.cfsmax]]] : []),
                              ...(st.type ? [typeExpr()] : []),
                              ...(st.sp ? [spExpr()] : [])],
          state: () => Object.assign({}, st),
          // the filters that are on, each its words and the change that takes it off (map_shell.js: a chip each under
          // "Filter creeks", its × taking it off); update(change) sets the filter, clear() takes them all off
          active: () => [st.fish ? {t: `${SCORES[st.score][0].toUpperCase() + SCORES[st.score].slice(1)} ${st.fish}+`, off: {fish: 0}} : null,
                         st.access ? {t: ACCESS[st.access], off: {access: ""}} : null,
                         st.drive ? {t: `Up to ${hm(st.drive)} drive`, off: {drive: 0}} : null,
                         st.sqmi || st.sqmax ? {t: `Drainage ${sizeWords()}`, off: {sqmi: 0, sqmax: 0}} : null,
                         st.cfs || st.cfsmax ? {t: `Mean flow ${rangeWords("cfs")}`, off: {cfs: 0, cfsmax: 0}} : null,
                         st.type ? {t: TYPES[st.type][1], off: {type: ""}} : null,
                         st.sp ? {t: spWords()[0].toUpperCase() + spWords().slice(1), off: {sp: "", kd: "", rec: false}} : null].filter(Boolean),
          update: change => { if (o) set(change, true); }, clear: () => { if (o) clear(); },
          // the chosen score (above): "" wild, "s" stocked, "b" the better; setScore changes it and filters again
          score: () => st.score, scoreOf, scoreExpr, scoreName: k => SCORES[k === undefined ? st.score : k],
          setScore: k => { st.score = k || ""; if (o) apply(); }};
})();
