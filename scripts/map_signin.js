// The optional sign-in: the same saved places, gauges and trips on each of a visitor's devices (the user, 2026-12-28: "I
// also want people to be able to sign in and save locations etc"). OFF while FIREBASE below is empty: then this file
// does nothing, shows nothing and asks nothing of anyone, and the maps work the same as with it (they never need it).
// What it is made of, and why Firebase, what is kept where, and the user's steps: docs/visits-and-sign-in.md. pages.py
// puts it in both map pages after map_saved.js, whose parts (savedPlaces.parts) are what it syncs and at whose foot it shows.
//
// Signing in: Google's own page asks for the account (scope "openid email": the address alone), and sends the browser
// back to lib/streams/signin.html, which returns here with Google's signed token; Firebase Authentication takes that for a
// session. Plain web requests, no script of theirs: their own library's redirect needs a helper page of another site,
// which Safari blocks, and pop-ups don't come back to an iPhone's Home Screen app.
//
// Syncing: one record per person in Firestore, people/<uid> {v: 1, data: the parts as JSON}, which its rules let only
// that person read, write or delete (tools/signin/firestore.rules). Each thing here and there is compared with what
// both had at the last sync (BASE): changed on one side, that side's stands (a deletion too); changed on both, the one
// changed last; deleted on one side and changed on the other, it stays. So nothing is lost to an old device coming back.
// It is written only over the version just read (Firestore's updateTime); else read and compared again. When: at the
// page's opening, 3 s after a change, as the connection comes back or the page is looked at again, and by the button.
// Without a connection everything works as without an account, and is synced later.
(function () {
  "use strict";
  const FIREBASE = {key: "", project: "", client: ""};       // the web API key, the project's id, Google's web client id
  const LOCAL = null;                                         // the tests' alone, Firebase's local emulator: {auth: "http://127.0.0.1:9099/", store: "http://127.0.0.1:8080"}
  const V = window.savedPlaces;
  if (!V || !FIREBASE.key || !FIREBASE.project) return;
  const AUTH = (LOCAL ? LOCAL.auth : "https://") + "identitytoolkit.googleapis.com/v1/accounts:";
  const TOKEN = (LOCAL ? LOCAL.auth : "https://") + "securetoken.googleapis.com/v1/token";
  const DOCS = (LOCAL ? LOCAL.store : "https://firestore.googleapis.com") + `/v1/projects/${FIREBASE.project}/databases/(default)/documents/people/`;
  const GOOGLE = "https://accounts.google.com/o/oauth2/v2/auth";
  // {uid, mail, rt: the refresh token}; {raw, state, back, then, t}: a sign-in under way; what signin.html got; {uid, rev, base, t}
  const SESSION = "streams.signin.v1", WAIT = "streams.signin.wait.v1", GOT = "streams.signin.got.v1", BASE = "streams.sync.v1";
  const MAX = 900000;                                         // bytes of the record (Firestore's limit is 1 MiB)
  const {esc, gone} = V;
  const me = () => { const s = V.read(SESSION); return s && s.uid && s.rt ? s : null; };
  const online = () => navigator.onLine !== false && !(window.StreamsOffline && StreamsOffline.net && !StreamsOffline.net());

  // ---- requests ----
  class Refused extends Error { constructor(code, status) { super(code); this.code = code; this.status = status; } }
  async function ask(url, o) {
    const c = new AbortController(), t = setTimeout(() => c.abort(), 15000);
    try {
      const r = await fetch(url, Object.assign({signal: c.signal, credentials: "omit", cache: "no-store"}, o));
      const js = await r.json().catch(() => ({}));
      if (!r.ok) { const e = (Array.isArray(js) ? js[0] : js).error || {}; throw new Refused(String(e.status && e.status !== "INVALID_ARGUMENT" ? e.status : e.message || r.status).split(" ")[0], r.status); }
      return js;
    } finally { clearTimeout(t); }
  }
  const post = (what, body) => ask(`${AUTH}${what}?key=${encodeURIComponent(FIREBASE.key)}`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  // an hour's token for the person signed in, got again before it runs out (fresh: a new one now)
  let idt = null;           // {uid, token, until}
  async function token(fresh) {
    const s = me();
    if (!s) throw new Refused("SIGNED_OUT", 401);
    if (!fresh && idt && idt.uid === s.uid && Date.now() < idt.until) return idt.token;
    const js = await ask(`${TOKEN}?key=${encodeURIComponent(FIREBASE.key)}`, {method: "POST", headers: {"Content-Type": "application/x-www-form-urlencoded"},
      body: new URLSearchParams({grant_type: "refresh_token", refresh_token: s.rt})});
    idt = {uid: s.uid, token: js.id_token, until: Date.now() + (Number(js.expires_in) - 120) * 1000};
    if (js.refresh_token && js.refresh_token !== s.rt) V.write(SESSION, Object.assign(s, {rt: js.refresh_token}));
    return idt.token;
  }
  const doc = async (method, query, body) => ask(DOCS + encodeURIComponent(me().uid) + (query ? "?" + new URLSearchParams(query) : ""),
    {method, headers: Object.assign({Authorization: "Bearer " + await token()}, body ? {"Content-Type": "application/json"} : {}), body: body && JSON.stringify(body)});

  // ---- signing in and out ----
  const rand = () => [...crypto.getRandomValues(new Uint8Array(24))].map(b => b.toString(16).padStart(2, "0")).join("");
  const sha = async s => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))].map(b => b.toString(16).padStart(2, "0")).join("");
  async function signIn(then) {
    if (!online()) { say = "No connection: sign in once you have one."; V.redraw(); return; }
    const raw = rand(), state = rand();
    if (!V.write(WAIT, {raw, state, back: location.href, then: then || "", uid: (me() || {}).uid || "", t: Date.now()})) { gone(WAIT); say = "This browser isn't letting the maps keep anything, so it can't stay signed in."; V.redraw(); return; }
    location.href = GOOGLE + "?" + new URLSearchParams({client_id: FIREBASE.client, redirect_uri: new URL("../lib/streams/signin.html", location.href).href, response_type: "id_token",
      scope: "openid email", nonce: await sha(raw), state, prompt: "select_account"});
  }
  // back from Google (signin.html): its token for a session
  async function finish() {
    const w = V.read(WAIT), g = V.read(GOT);
    gone(GOT);
    if (!g) return;
    gone(WAIT);
    if (!w || Date.now() - g.t > 5 * 60e3) return;
    V.open();
    if (g.error || !g.token) { say = g.error === "access_denied" ? "Not signed in: you closed Google's page." : "Google didn't sign you in. Please try again."; V.redraw(); return; }
    busy = "Signing in…"; V.redraw();
    try {
      const js = await post("signInWithIdp", {postBody: new URLSearchParams({id_token: g.token, providerId: "google.com", nonce: w.raw}).toString(), requestUri: location.origin,
                                              returnSecureToken: true, returnIdpCredential: false});
      if (!js.localId || !js.refreshToken) throw new Refused("NO_SESSION", 400);
      // (signed in again to delete an account: that one, or none)
      if (w.then === "delete" && w.uid !== js.localId) { busy = ask1 = ""; say = "That was another Google account, so nothing was deleted. Try again with the one you signed in with here."; V.redraw(); return; }
      const was = V.read(BASE);
      if (was && was.uid !== js.localId) gone(BASE);           // another person's: compared from nothing
      if (!V.write(SESSION, {uid: js.localId, mail: V.line(js.email, 120), rt: js.refreshToken})) { gone(SESSION); busy = ""; say = "There is no room left in this browser's storage to stay signed in."; V.redraw(); return; }
      idt = {uid: js.localId, token: js.idToken, until: Date.now() + (Number(js.expiresIn) - 120) * 1000};
      busy = "";
      if (w.then === "delete") { await erase(); return; }
      V.toast("Signed in"); panel = "";
      await sync();
    } catch (e) { busy = ""; say = words(e, "Couldn't sign you in"); V.redraw(); }
  }
  function forget() { gone(SESSION); gone(BASE); idt = null; panel = ask1 = late = ""; }
  // takeOff: what is saved goes from this device too (a borrowed or shared one); the account keeps it
  async function signOut(takeOff) {
    if (takeOff) {
      if (running) await running;                               // (one under way may have missed the last change)
      const left = await sync();
      if (left !== true) { say = "Not signed out yet: your last changes aren't in your account. Try again with a connection."; V.redraw(); return; }
      quiet(() => V.parts().forEach(p => p.set([])));
    }
    forget();
    say = takeOff ? "Signed out, and your places are off this device. They are still in your account." : "Signed out. Your places stay on this device.";
    V.redraw();
  }
  // the account and all it holds: the record first, then the account itself. What is saved on this device stays
  async function erase() {
    if (!online()) { say = "No connection: delete it once you have one."; V.redraw(); return; }
    clearTimeout(timer); again = false;
    if (running) await running;
    if (!me()) return;                                        // (that one found the account already gone)
    busy = "Deleting…"; V.redraw();
    try {
      await alone(async () => {                               // (no sync between the two, which would write the record again)
        try { await doc("DELETE"); } catch (e) { if (e.status !== 404) throw e; }
        await post("delete", {idToken: await token()});
        forget();
      });
      say = "Your account and everything in it are deleted. What you saved stays on this device.";
    } catch (e) {
      if (/TOO_OLD|TOKEN_EXPIRED|INVALID_ID_TOKEN/.test(e.code || "")) { gone(BASE); busy = ""; ask1 = "again"; say = "Google asks you to sign in once more before the account can go."; V.redraw(); return; }
      if (/USER_NOT_FOUND/.test(e.code || "")) { forget(); say = "That account was already deleted. What you saved stays on this device."; }
      else say = words(e, "Couldn't delete it");
    }
    busy = ""; V.redraw();
  }

  // ---- syncing ----
  // a thing's fingerprint: its fields in one order (cyrb53)
  function print(x) {
    if (!x) return "";
    const flat = v => v && typeof v === "object" ? (Array.isArray(v) ? v.map(flat) : Object.keys(v).sort().filter(k => v[k] != null).map(k => [k, flat(v[k])])) : v, s = JSON.stringify(flat(x));
    let a = 0xdeadbeef, b = 0x41c6ce57;
    for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677); }
    a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909); b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909);
    return (4294967296 * (2097151 & b) + (a >>> 0)).toString(36);
  }
  // one part's things, here and there, against what both had: [the list, whether here changes, whether there does]
  function join(p, here, there, base) {
    const H = new Map(here.map(x => [p.id(x), x])), T = new Map(there.map(x => [p.id(x), x])), out = [];
    let h = false, t = false;
    new Set([...H.keys(), ...T.keys()]).forEach(id => {
      const a = H.get(id), b = T.get(id), pa = print(a), pb = print(b), was = (base || {})[id] || "";
      const x = pa === pb || pb === was ? a : pa === was ? b : !a ? b : !b ? a : V.stamp(b) > V.stamp(a) ? b : a;
      if (x) out.push(x);
      if (print(x) !== pa) h = true;
      if (print(x) !== pb) t = true;
    });
    return [out, h, t];
  }
  const clean = (p, L) => (Array.isArray(L) ? L : []).map(p.clean).filter(Boolean);
  let mine = false;                      // the change is the sync's own
  const quiet = fn => { mine = true; try { fn(); document.dispatchEvent(new CustomEvent("saved-places")); } finally { mine = false; } };
  async function round() {
    const s = me(), P = V.parts();
    if (!s) return false;
    for (let go = 0; go < 5; go++) {
      let B = V.read(BASE), d = null;
      if (!B || B.uid !== s.uid) B = {uid: s.uid, rev: "", base: {}};
      try { d = await doc("GET"); } catch (e) { if (e.status !== 404) throw e; }
      // a record that was there and is not: deleted from another device. A new token says whether the account is too
      if (!d && B.rev) { await token(true); B = {uid: s.uid, rev: "", base: {}}; }
      let R = {};
      try { R = JSON.parse(d.fields.data.stringValue) || {}; } catch (e) { /* none yet */ }
      if (!me() || me().uid !== s.uid) return false;           // signed out meanwhile
      const all = {}, prints = {};
      let push = !d;
      quiet(() => P.forEach(p => {
        const [L, h, t] = join(p, clean(p, p.all()), clean(p, R[p.k]), B.base[p.k]);
        if (h) p.set(L.concat(p.all().filter(x => !p.clean(x))));       // (what the check refuses stays as it is, here alone)
        push = push || t;
        all[p.k] = L; prints[p.k] = Object.fromEntries(L.map(x => [p.id(x), print(x)]));
      }));
      if (push) {
        // (a part an older or newer page of ours kept stays in the record)
        const data = JSON.stringify(Object.assign({}, R, all));
        if (new TextEncoder().encode(data).length > MAX) throw new Refused("TOO_MUCH", 400);
        try { d = await doc("PATCH", d ? {"currentDocument.updateTime": d.updateTime} : {"currentDocument.exists": "false"}, {fields: {v: {integerValue: "1"}, data: {stringValue: data}}}); }
        catch (e) { if (/FAILED_PRECONDITION|ALREADY_EXISTS|ABORTED|NOT_FOUND/.test(e.code)) continue; throw e; }       // written from another device since
      }
      V.write(BASE, {uid: s.uid, rev: d.updateTime, base: prints, t: Date.now()});
      return true;
    }
    throw new Refused("BUSY", 409);
  }
  // true once this device and the account match; one at a time, over every open tab
  const alone = f => navigator.locks ? navigator.locks.request("streams-sync", f) : Promise.resolve().then(f);
  let running = null, again = false, timer = 0;
  function sync() {
    if (!me()) return Promise.resolve(false);
    if (running) { again = true; return running; }
    if (!online()) { V.redraw(); return Promise.resolve(false); }
    busy = busy || "Syncing…"; V.redraw();
    running = alone(round).then(ok => { if (ok) late = ""; return ok; }, e => {
      // (the account is gone or shut: signed out here, and what was saved stays)
      if (/USER_NOT_FOUND|USER_DISABLED|TOKEN_EXPIRED|INVALID_REFRESH_TOKEN|SIGNED_OUT/.test(e.code || "")) { forget(); say = "You are signed out: the account was deleted, or the sign-in ran out. Your places stay on this device."; }
      else late = words(e, "Not synced yet");
      return false;
    }).then(ok => { running = null; busy = ""; V.redraw(); if (again) { again = false; soon(); } return ok; });
    return running;
  }
  const soon = (ms = 3000) => { clearTimeout(timer); timer = setTimeout(sync, ms); };
  const words = (e, what) => what + (e.code === "TOO_MUCH" ? ": there is too much saved for an account. Delete some, or save a copy." : e.code ? ` (${e.code}). Everything is still on this device.`
    : ": no answer. Everything is still on this device, and it tries again later.");

  // ---- at the list's foot ----
  // say: the answer to what was tapped, until the next tap; late: why the last sync failed; panel: "what" or "account"; ask1: the question it asks
  let say = "", late = "", busy = "", panel = "", ask1 = "";
  const ago = t => { const m = Math.round((Date.now() - t) / 60e3); return m < 1 ? "just now" : m < 60 ? `${m} min ago` : new Date(t).toLocaleString("en-US", {month: "short", day: "numeric", hour: "numeric", minute: "2-digit"}); };
  const WHAT = `<div class="si-w">You don't need to sign in: the maps work the same without it. If you do, your Google email address and the places, gauges and trips you saved are kept in an account, so your devices match. ` +
    `They are kept with Google Firebase, which also logs the internet address you sign in from for a few weeks. You can see them, and so can the person who runs these maps. ` +
    `They aren't sold or shared. "Delete account" here removes them.</div>`;
  const btn = (k, t, cls) => `<button type="button" data-in="${k}"${cls ? ` class="${cls}"` : ""}>${t}</button>`;
  function html() {
    const s = me(), B = V.read(BASE);
    const note = (busy ? `<div class="si-m">${esc(busy)}</div>` : "") + [say, me() ? late : ""].filter(Boolean).map(t => `<div class="si-m" role="status">${esc(t)}</div>`).join("");
    if (!s) return `<div class="si">${note}<div class="sv-bs">${btn("in", "Sign in with Google", "pri")}</div><div class="si-l"><span>Optional: the same places on all your devices.</span><button type="button" data-in="what" aria-expanded="${panel === "what"}">What is kept?</button></div>${panel === "what" ? WHAT : ""}</div>`;
    return `<div class="si">${note}<div class="si-l"><span>Signed in as <b>${esc(s.mail || "your Google account")}</b>${late ? "" : B && B.t ? " · synced " + ago(B.t) : " · not synced yet"}</span><button type="button" data-in="account" aria-expanded="${panel === "account"}">Account</button></div>` + (panel === "what" ? WHAT : "") +
      (panel !== "account" ? "" : ask1 === "out" ? `<div class="si-w">Keep your places on this device after you sign out?</div><div class="sv-bs">${btn("out-keep", "Keep them")}${btn("out-off", "Take them off")}</div>` :
        ask1 === "del" ? `<div class="si-w">Delete the account, and the places and trips in it? This can't be undone. What is saved on this device stays.</div><div class="sv-bs">${btn("del-yes", "Delete it", "del")}${btn("no", "Keep it")}</div>` :
        ask1 === "again" ? `<div class="sv-bs">${btn("del-in", "Sign in and delete it", "del")}${btn("no", "Keep it")}</div>` :
        `<div class="sv-bs">${btn("sync", "Sync now")}${btn("out", "Sign out")}</div><div class="sv-bs">${btn("what", "What is kept?")}${btn("del", "Delete account", "del")}</div>`) + `</div>`;
  }
  V.addFoot({html, where: () => me() ? "Kept in this browser and in your account." : ""});
  document.addEventListener("click", e => {
    const b = e.target.closest && e.target.closest("#sv [data-in]");
    if (!b || busy) return;
    const k = b.dataset.in;
    if (k !== "sync") say = "";
    if (k === "in") { signIn(); return; }
    if (k === "del-in") { signIn("delete"); return; }
    if (k === "what" || k === "account") { panel = panel === k ? "" : k; ask1 = ""; }
    else if (k === "out" || k === "del") ask1 = k;
    else if (k === "no") ask1 = "";
    else if (k === "out-keep" || k === "out-off") { ask1 = ""; signOut(k === "out-off"); return; }
    else if (k === "del-yes") { ask1 = ""; erase(); return; }
    else if (k === "sync") { sync(); return; }
    V.redraw();
  });

  // ---- when ----
  document.addEventListener("saved-places", () => { if (!mine && me()) soon(); });
  document.addEventListener("visibilitychange", () => { const B = V.read(BASE); if (document.visibilityState === "visible" && me() && !(B && Date.now() - B.t < 5 * 60e3)) sync(); });
  addEventListener("online", () => { if (me()) soon(1000); });
  const st = document.createElement("style");
  st.id = "si-css";
  st.textContent = `.si{border-top:1px solid #e9ecef;margin-top:8px;padding-top:6px;font-size:13px;max-height:46vh;overflow-y:auto}.si-l{display:flex;align-items:center;gap:6px}.si-l span{flex:1;overflow-wrap:anywhere}
#sv .si-l button{border:0;background:none;padding:0 4px;white-space:nowrap}.si-m{background:#f1f3f5;border-radius:8px;padding:8px 10px;margin:4px 0;color:#1d2329}.si-w{margin:6px 0;color:#343a40}`;
  document.head.appendChild(st);
  // (once the page's other scripts are in: offline.js says whether there is a connection)
  const start = () => finish().then(() => { if (me() && !running) sync(); });
  if (document.readyState === "complete") start(); else addEventListener("load", start, {once: true});
  window.streamsSync = {sync, join, print, me};
})();
