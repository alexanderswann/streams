// The map page's layout, phone first (the user, 2026-11-30: "simpler phone layout and simpler more intuitive layout in
// general", picking option A of ui-redesign: "search + bottom sheet"). 06_map.py puts this file in both map pages
// (map3d.html, 2D and 3D); map3d.html calls mapShell.init once its map, panels and tools are built, and opens every
// popup through mapShell.popup. It moves the page's own pieces, with their own handlers, into a new layout; nothing
// is cut, and what was on the screen at all times is one tap away:
//  - a bar at the top: ☰ (the menu) and #shell-search, where the map search mounts (it shows the area's name until
//    then); the filter notes under it;
//  - round buttons on the right (phone): layers, 2D/3D, my location, My Waters;
//  - one sheet at the bottom (phone) or a sidebar on the left (desktop): the area, the shortcuts (each turns on a set
//    of layers, as their own switches do), "Filter creeks" (the creek filters, opened in place), the colour modes, the
//    legend and the drainage list;
//  - a popup is that sheet (phone: half the screen, dragged up for all of it or down to close; desktop: the sidebar),
//    and a stream's is a card: its score, how it is now, how far, "Directions to the trailhead" (Apple Maps on an
//    Apple device, else Google Maps, given only the trailhead's coordinates), Route, Share, Profile, Similar, then the
//    popup's own rows in folded sections (why the score, best time, getting there, water, trout);
//  - "Map layers" (the old "View & layers"): a way to the filters, then the layers by purpose (streams, fish, waterfalls &
//    swimming, getting there, land), base map and terrain, and "More layers" for the rest and anything new;
//  - the menu: another area, all areas, My Waters, offline, measure, creek profiles, credits;
//  - "List creeks" beside "Filter creeks": the ranked creeks in view with numbered pins (map_list.js; the user, 2026-12-28);
//  - a hint on the first visit.
(function () {
  const narrow = () => window.innerWidth <= 640;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const make = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  // the fish score's colours (map3d.html: LOW, LOWCOL, RAMP)
  const LOW = 15, LOWCOL = "#8d9aa8", RAMP = ["#3fb0a8", "#2a93c4", "#2a6fc0", "#3a4fb0", "#4b2f9c", "#3a1670"];
  const fsCol = v => v < LOW ? LOWCOL : RAMP[Math.min(RAMP.length - 1, Math.floor((v - LOW) / ((100 - LOW) / RAMP.length)))];
  const IC = {
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    layers: '<path d="M12 4l9 5-9 5-9-5z"/><path d="M3 14l9 5 9-5"/>',
    car: '<path d="M4 16v-4l2-5h12l2 5v4z"/><circle cx="8" cy="16.5" r="1.6"/><circle cx="16" cy="16.5" r="1.6"/>',
    boot: '<path d="M7 3h5v8l6 3v5H6z"/><path d="M6 19h12"/>',
    bike: '<circle cx="6" cy="16" r="3.5"/><circle cx="18" cy="16" r="3.5"/><path d="M6 16l4-8h5l3 8M10 8l3 8"/>',
    route: '<circle cx="6" cy="18" r="2.2"/><circle cx="18" cy="6" r="2.2"/><path d="M8 18h6a3.5 3.5 0 000-7h-4a3.5 3.5 0 010-7h6"/>',
    share: '<path d="M12 3v12M7.5 7.5L12 3l4.5 4.5"/><path d="M5 12v7h14v-7"/>',
    prof: '<path d="M3 18l5-6 4 3 4-7 5 5"/><path d="M3 21h18"/>',
    like: '<circle cx="8" cy="12" r="4"/><circle cx="16" cy="12" r="4"/>',
    fish: '<path d="M3 12c3-4 8-5 12-3l4-3v12l-4-3c-4 2-9 1-12-3z"/>',
    drop: '<path d="M12 3c3 5 6 8 6 11a6 6 0 01-12 0c0-3 3-6 6-11z"/>',
    p: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M10 17V8h3a2.5 2.5 0 010 5h-3"/>',
    tree: '<path d="M12 3l6 9h-4l5 7H5l5-7H6z"/><path d="M12 19v3"/>',
    globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c3 3 3 14 0 17M12 3.5c-3 3-3 14 0 17"/>',
    star: '<path d="M12 3.5l2.6 5.3 5.8.8-4.2 4.1 1 5.8L12 16.8l-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/>',
    dl: '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5"/><path d="M5 19h14"/>',
    ruler: '<path d="M3 17L17 3l4 4L7 21z"/><path d="M7 13l2 2M10 10l2 2M13 7l2 2"/>',
    info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.5"/>',
    msg: '<path d="M4 5h16v11H9l-5 4z"/>',
    map: '<path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z"/><path d="M9 4v14M15 6v14"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    sat: '<rect x="9.2" y="9.2" width="5.6" height="5.6" rx="1" transform="rotate(45 12 12)"/><path d="M8.6 8.6L5 5M4 8l4-4 2.5 2.5L6.5 10.5zM15.4 15.4L19 19M13.5 17.5l4-4L20 16l-4 4zM5 15a4.5 4.5 0 004 4"/>',
    list: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
    back: '<path d="M15 5l-7 7 7 7"/>',
    filter: '<path d="M4 5h16l-6 7.5V19l-4 1.5v-8z"/>',
  };
  const ic = k => `<svg class="shi" viewBox="0 0 24 24" aria-hidden="true">${IC[k]}</svg>`;

  // ---- the styles ----
  function style() {
    if (document.getElementById("shell-css")) return;
    const st = document.createElement("style");
    st.id = "shell-css";
    st.textContent = `
body.shell{--top:calc(env(safe-area-inset-top) + 8px);--sheet:150px;-webkit-text-size-adjust:100%}
/* a touch screen: selects and text boxes at 16 px, as iOS zooms the page into one under 16 px when it is tapped and
   leaves it zoomed ("When" was 12 px, "Go to another area" 11 px, the offline zoom pickers 12 px: 2026-12-01) */
@media (pointer:coarse){.shell select,.shell textarea,.shell input:not([type=checkbox]):not([type=radio]):not([type=range]){font-size:16px!important}}
.shell .shi{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round;flex:none}
.shell #legend{display:none!important}
#shell-top{position:fixed;z-index:8;top:var(--top);left:10px;right:10px;height:48px;background:#fff;border-radius:24px;
  box-shadow:0 2px 10px rgba(0,0,0,.2);display:flex;align-items:center;gap:6px;padding:0 6px 0 4px}
#shell-top .sh-menu{border:0;background:none;width:40px;height:40px;border-radius:20px;color:#343a40;display:flex;align-items:center;justify-content:center;cursor:pointer}
#shell-search{flex:1;min-width:0;display:flex;align-items:center}
#shell-search .sh-area{font:600 15px/1.2 system-ui,-apple-system,sans-serif;color:#1d2329;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
  border:0;background:none;padding:8px 4px;cursor:pointer;max-width:100%;text-align:left}
#shell-results:empty{display:none}
#shell-results{position:fixed;z-index:9;top:calc(var(--top) + 54px);left:10px;right:10px;max-height:60vh;overflow:auto;background:#fff;border-radius:14px;box-shadow:0 4px 16px rgba(0,0,0,.22)}
#shell-notes{position:fixed;z-index:7;top:calc(var(--top) + 54px);left:10px;right:66px;display:flex;flex-direction:column;gap:4px;pointer-events:none}
#shell-notes>*{pointer-events:auto;background:rgba(255,255,255,.96);border-radius:10px;box-shadow:0 1px 6px rgba(0,0,0,.18);padding:4px 8px;font-size:12px}
#shell-notes.sh-under{display:none}
#shell-notes>[hidden],#shell-notes>:empty{display:none}
#shell-fabs{position:fixed;z-index:7;right:10px;top:calc(var(--top) + 58px);display:flex;flex-direction:column;gap:10px;align-items:flex-end}
#shell-fabs>*{margin:0!important}
.sh-fab,#shell-fabs .maplibregl-ctrl-group{width:46px;height:46px;border-radius:23px!important;background:#fff;box-shadow:0 2px 10px rgba(0,0,0,.2)!important;
  border:0;display:flex;align-items:center;justify-content:center;color:#343a40;font:700 14px system-ui,sans-serif;text-decoration:none;cursor:pointer;overflow:hidden}
#shell-fabs .maplibregl-ctrl-group button{width:46px;height:46px;border:0}
.sh-sat.on{background:#1864ab;color:#fff}
.sh-sheet{position:fixed;z-index:6;left:0;right:0;bottom:0;background:#fff;border-radius:16px 16px 0 0;box-shadow:0 -3px 16px rgba(0,0,0,.18);
  padding:0 14px calc(12px + env(safe-area-inset-bottom));font:14px/1.4 system-ui,-apple-system,sans-serif;color:#1d2329;max-height:calc(100% - var(--top) - 60px);display:flex;flex-direction:column}
.sh-grab{flex:none;height:22px;display:flex;align-items:center;justify-content:center;cursor:grab;touch-action:none}
.sh-grab::before{content:"";width:38px;height:5px;border-radius:3px;background:#ced4da}
#shell-home .sh-hd{display:flex;align-items:baseline;gap:8px}
#shell-home .sh-sub{color:#6c757d;font-size:13px;margin-top:0}
#shell-home .sh-status{font-size:13px;margin:0 0 6px;padding:5px 9px;border-radius:8px;background:#f1f3f5;color:#343a40;cursor:pointer}
#shell-home .sh-status.ok{background:#ebf6ec;color:#2b8a3e}#shell-home .sh-status.warn{background:#fff6e5;color:#b35c00}
#shell-menu .sh-mi small{display:block;color:#6c757d;font-size:12.5px}
.sh-chips{display:flex;gap:8px;margin:10px -14px 4px;padding:0 14px 2px;overflow-x:auto;scrollbar-width:none;flex:none}
.sh-chips::-webkit-scrollbar{display:none}
.sh-chip{flex:none;display:flex;align-items:center;gap:6px;border:1px solid #d0d5db;border-radius:18px;padding:7px 12px;font:500 14px system-ui,sans-serif;background:#fff;color:#212529;cursor:pointer}
.sh-chip .shi{width:17px;height:17px}.sh-chip.on{background:#1864ab;border-color:#1864ab;color:#fff}
#shell-keys{flex:none;font-size:13px}#shell-keys:empty{display:none}
#shell-home .sh-body{overflow-y:auto;min-height:0;margin:0 -14px;padding:4px 14px 0}
#shell-home:not(.open) .sh-body{display:none}
#shell-home .sh-more{border:0;background:none;color:#1864ab;font:600 13px system-ui,sans-serif;padding:4px 0;cursor:pointer}
#shell-home.open .sh-more{display:none}
#shell-home #modes{margin-top:4px}
.shell.pop-open #shell-home{display:none}
#shell-hint{position:fixed;z-index:9;left:50%;transform:translateX(-50%);bottom:calc(var(--sheet) + 14px);background:#1d2329;color:#fff;border-radius:12px;
  padding:10px 14px;font:14px/1.35 system-ui,sans-serif;width:max-content;max-width:300px;box-shadow:0 4px 14px rgba(0,0,0,.3)}
#shell-hint::after{content:"";position:absolute;left:50%;bottom:-7px;margin-left:-7px;border:7px solid transparent;border-bottom:0;border-top-color:#1d2329}
#shell-hint button{border:0;background:none;color:#74c0fc;font:600 14px system-ui,sans-serif;margin-left:8px;cursor:pointer;padding:0}
/* the controls at the bottom of the map ride above the sheet */
.shell .maplibregl-ctrl-bottom-right,.shell .maplibregl-ctrl-bottom-left{bottom:calc(var(--sheet) - 6px)}
.shell.sh-tall .maplibregl-ctrl-bottom-right,.shell.sh-tall .maplibregl-ctrl-bottom-left{display:none}
.shell .mt-go{display:none!important}
.shell .mt-measure:has(.mt-panel[hidden]){display:none!important}
.shell .mt-measure{position:fixed!important;top:calc(var(--top) + 58px);left:10px;z-index:7;max-width:calc(100% - 80px)}
/* the menu */
#shell-scrim{position:fixed;inset:0;z-index:10;background:rgba(0,0,0,.28)}
#shell-scrim[hidden],#shell-menu[hidden]{display:none}
#shell-menu{position:fixed;z-index:11;top:0;bottom:0;left:0;width:min(320px,86vw);background:#fff;overflow-y:auto;
  padding:calc(env(safe-area-inset-top) + 14px) 16px 24px;box-shadow:4px 0 20px rgba(0,0,0,.25);font:15px/1.35 system-ui,-apple-system,sans-serif;color:#1d2329}
#shell-menu .sh-x{position:absolute;top:calc(env(safe-area-inset-top) + 6px);right:6px;width:44px;height:44px;border:0;background:none;color:#495057;display:flex;align-items:center;justify-content:center;cursor:pointer}
#shell-menu h2{font-size:20px;margin:2px 0 2px}#shell-menu .sh-sub{color:#6c757d;font-size:13px;margin-bottom:8px}
#shell-menu .sh-mi{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid #edf0f2;color:#1d2329;text-decoration:none;
  background:none;border-left:0;border-right:0;border-top:0;width:100%;font:inherit;text-align:left;cursor:pointer;position:relative}
#shell-menu .sh-mi .shi{color:#1864ab}
#shell-menu .sh-mi select{position:absolute;inset:0;opacity:0;width:100%;cursor:pointer;font-size:16px}
#shell-menu details>summary{list-style:none}#shell-menu details>summary::-webkit-details-marker{display:none}
#shell-menu details[open]>summary{border-bottom:0}
#shell-menu .sh-ofl{padding:0 0 10px;border-bottom:1px solid #edf0f2;font-size:13px}
/* Map layers */
.shell #layers{font-size:13px}
.shell #layers .ph b{font-size:15px}
.shell #shell-home .dl{max-height:none}
.shell #layers>.sfnote,.shell #layers>.lknote{display:none}
.sh-grp{background:#f8f9fa;border-radius:10px;padding:2px 10px 4px;margin:8px 0 0}
.sh-gt{display:flex;align-items:center;gap:7px;font-weight:700;font-size:13px;padding:7px 0 3px;color:#343a40}
.sh-gt .shi{width:17px;height:17px;color:#1864ab}
.sh-grp label.li{padding:4px 0;min-height:30px}
details.sh-grp>summary{list-style:none;cursor:pointer}details.sh-grp>summary::-webkit-details-marker{display:none}
details.sh-grp>summary .sh-gt::after{content:"›";margin-left:auto;color:#adb5bd;font-size:16px;transition:transform .15s}
details.sh-grp[open]>summary .sh-gt::after{transform:rotate(90deg)}
.sh-grp .sh-v{color:#7a828c;font-weight:400;font-size:11.5px;margin-left:6px}
.sh-grp .grp .gm.sh-fold{display:none}
.sh-grp .sh-left{font-size:12px;color:#495057;padding:0 0 6px 52px;line-height:1.4}.sh-left summary{cursor:pointer;color:#1864ab;padding:4px 0}.sh-left ul{margin:2px 0;padding-left:16px}.sh-left li{margin:3px 0;overflow-wrap:anywhere}
.sh-grp .sh-types{border:0;background:none;color:#1864ab;font:12px system-ui,sans-serif;padding:0 0 4px 26px;cursor:pointer}
/* a popup is the sheet */
.shell .maplibregl-popup.sh-pop{position:fixed!important;transform:none!important;top:auto;left:0;right:0;bottom:0;max-width:none!important;
  display:block;z-index:12;opacity:1!important;pointer-events:auto;will-change:auto}
.shell .sh-pop .maplibregl-popup-tip{display:none}
.shell .sh-pop .maplibregl-popup-content{height:var(--pop-h,58vh);max-height:calc(100vh - var(--top) - 8px)!important;max-width:none;border-radius:16px 16px 0 0;
  padding:0 16px calc(16px + env(safe-area-inset-bottom));box-shadow:0 -3px 16px rgba(0,0,0,.22);font:14px/1.42 system-ui,-apple-system,sans-serif;transition:height .18s}
.shell .sh-pop.dragging .maplibregl-popup-content{transition:none}
.shell .sh-pop .maplibregl-popup-close-button{width:34px;height:34px;font-size:24px;top:0;margin:4px -8px 0 4px;border-radius:17px;color:#868e96;background:#f1f3f5}
.shell .sh-pop .sh-grab{position:sticky;top:0;z-index:0;background:#fff;margin:0 -16px;}
.shell .sh-pop .pp{position:relative}
.shell .sh-pop .pp>b,.sh-card .sh-name{font-size:19px;letter-spacing:-.2px}
.sh-card .sh-hd{display:flex;gap:12px;align-items:flex-start;margin-top:2px}
.sh-card .sh-badge{width:60px;height:60px;border-radius:14px;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;flex:none}
.sh-card .sh-badge b{font-size:25px;line-height:1}.sh-card .sh-badge span{font-size:9.5px;letter-spacing:.06em;margin-top:2px;opacity:.9}
.sh-card .sh-name{font-weight:700;display:block;padding-right:30px}
.sh-card .dw{margin:1px 0 0;color:#495057}
.sh-card .sh-rank{color:#495057;font-size:13px}
.sh-card .sh-know{margin-top:10px;font-size:14px;line-height:1.4;color:#343a40}.sh-card .sh-know.good b{color:#2b8a3e}
.sh-card .sh-care{margin-top:6px;padding:6px 10px;border-radius:8px;background:#fff6e5;color:#8a4600;font-size:13px;line-height:1.35}
.sh-card .sh-permit{margin-top:8px;padding-left:10px;border-left:3px solid #ced4da;color:#343a40;font-size:13px;line-height:1.35}
.sh-card .sh-permit div+div{margin-top:4px}.sh-card .sh-permit details{display:inline}.sh-card .sh-permit summary{display:inline;color:#1864ab;cursor:pointer;list-style:none}
.sh-card .sh-permit summary::-webkit-details-marker{display:none}.sh-card .sh-permit summary::after{content:" ▾"}.sh-card .sh-permit details[open] summary{display:block}.sh-card .sh-permit a{display:inline-block}.sh-card .sh-permit a{color:#495057;white-space:nowrap}
.sh-card .sh-now{border-radius:10px;padding:7px 10px;margin-top:10px;background:#f1f3f5}
.sh-card .sh-now.good{background:#ebf6ec}.sh-card .sh-now.good b{color:#2b8a3e}
.sh-card .sh-now.fair{background:#fff6e5}.sh-card .sh-now.fair b{color:#b35c00}
.sh-card .sh-fly{margin-top:4px;padding-top:4px;border-top:1px solid rgba(0,0,0,.08)}
.sh-card .sh-trip{display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:9px;color:#343a40}
.sh-card .sh-trip span{display:flex;align-items:center;gap:5px}.sh-card .sh-trip .shi{width:18px;height:18px;color:#6c757d}
.sh-card .sh-warn{margin-top:8px}.sh-card .sh-warn div{color:#a61e4d}
.sh-card .sh-go{display:flex;align-items:center;justify-content:center;gap:8px;background:#1864ab;color:#fff!important;font-weight:600;font-size:16px;
  border-radius:12px;height:46px;margin-top:12px;text-decoration:none}
.sh-card .sh-go[hidden]{display:none}
.sh-card .sh-acts{display:flex;justify-content:space-around;margin:12px -6px 4px}
.sh-card .sh-act{display:flex;flex-direction:column;align-items:center;gap:3px;min-width:64px;font:12px system-ui,sans-serif;color:#1864ab;
  background:none;border:0;cursor:pointer;text-decoration:none;padding:0}
.sh-card .sh-act .shi{width:40px;height:40px;padding:9px;border-radius:20px;background:#e7f0fb}
.sh-card .sh-act[hidden]{display:none}
.sh-card details.sh-sec{border-top:1px solid #edf0f2}
.sh-card details.sh-sec>summary{display:flex;align-items:baseline;gap:8px;padding:12px 0;list-style:none;cursor:pointer;font-weight:600;font-size:15px}
.sh-card details.sh-sec>summary::-webkit-details-marker{display:none}
.sh-card details.sh-sec>summary .v{margin-left:auto;color:#6c757d;font-weight:400;font-size:13px;text-align:right}
.sh-card details.sh-sec>summary::after{content:"›";color:#adb5bd;font-size:18px;line-height:1;transition:transform .15s}
.sh-card details.sh-sec[open]>summary::after{transform:rotate(90deg)}
.sh-card details.sh-sec>div{padding:0 0 10px}
.sh-card .sh-sec table{margin:0}
.sh-card .sh-sec td{padding:3px 10px 3px 0}
.shell .sh-pop .sh-sec .fsb{display:block!important;position:static!important;box-shadow:none!important;border:0!important;padding:0!important;margin:0!important;background:none!important}
.shell .sh-pop .sh-sec .fsb .fsh{display:none}
.shell .sh-pop .sh-sec td.calc{border-top:0;padding-top:0}
.shell .sh-pop .sh-sec .calh{display:none}
.shell .sh-pop .lkb{font-size:13px}
.fl-box{margin:6px -14px 0;padding:0 14px;border-top:1px solid #edf0f2}.fl-box[hidden]{display:none}
.fl-hd{display:flex;align-items:baseline;gap:8px;padding:8px 0 2px;font-size:15px}.fl-hd .fl-n{margin-left:auto;color:#868e96;font-size:12px}
.fl-tabs{display:flex;background:#f1f3f5;border-radius:9px;padding:2px;margin:4px 0}
.fl-tabs span{flex:1;text-align:center;padding:6px 0;font:13px system-ui,sans-serif;border-radius:7px;color:#495057;cursor:pointer}
.fl-tabs span.on{background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.15);font-weight:600;color:#111}
.fall-card .sh-badge.un{background:#fff!important;border:2.5px dashed currentColor}
.fl-f{display:flex;gap:8px;margin:7px 0 4px}.fl-f select{min-width:0;height:36px;border:1px solid #d0d5db;border-radius:18px;background:#fff;color:#212529;font:500 16px system-ui,sans-serif;padding:0 10px}
.fl-f select.on{border-color:#1864ab;background:#e7f0fb;color:#0b4f8a;font-weight:600}.fl-f .sh-chip{height:36px}
.fl-d small{display:flex;align-items:center;justify-content:flex-end;gap:3px;color:#6c757d;font-size:12.5px;margin-top:1px}.fl-d .shi{width:15px;height:15px}.fl-d{text-align:right}
.fl-rows{max-height:40vh;overflow-y:auto;margin:0 -14px;padding:0 14px}
/* the list open takes most of the panel (the user, 2026-12-01: "the list is super small and only displays 3 at a time"):
   on the phone sheet's first height most of the screen's lower half; opened, the whole list with the legend below it, the
   sheet scrolling; on the side panel the panel's height less the bars above it, the legend below it */
#shell-home.fl-on{overflow-y:auto}#shell-home.fl-on .sh-body{flex:none;overflow:visible;min-height:auto}
#shell-home.open .fl-rows{max-height:none;overflow:visible}
/* the creek filters: the button and a chip for each filter that is on (a row that scrolls sideways on a phone), the
   sliders under them in place, the sheet scrolling while they are open */
.sh-fbar{display:flex;align-items:center;gap:6px;margin:4px -14px 2px;padding:0 14px 2px;overflow-x:auto;scrollbar-width:none;flex:none}
.sh-fbar::-webkit-scrollbar{display:none}.sh-fbar[hidden],.sh-fbox[hidden]{display:none}
.sh-fbtn .sh-fn{min-width:19px;height:19px;border-radius:10px;background:#fff;color:#1864ab;font:700 12px/19px system-ui,sans-serif;text-align:center;padding:0 4px;box-sizing:border-box}
.sh-fbtn .sh-fv{color:#adb5bd;font-size:17px;line-height:1;margin-left:1px;transition:transform .15s}.sh-fbtn.on .sh-fv{color:#cfe2f5}
.sh-fbtn[aria-expanded=true] .sh-fv{transform:rotate(90deg)}
.sh-fp{flex:none;display:flex;align-items:center;gap:1px;border-radius:16px;background:#e7f0fb;color:#0b4f8a;font:600 13px system-ui,sans-serif;padding:0 0 0 11px;white-space:nowrap}
.sh-fp button{border:0;background:none;width:32px;height:32px;padding:8px;color:#1864ab;cursor:pointer}.sh-fp .shi{width:16px;height:16px}
.sh-fclr{flex:none;border:0;background:none;color:#1864ab;font:600 13px system-ui,sans-serif;padding:6px 4px;cursor:pointer;white-space:nowrap}
.sh-fnone{flex:none;color:#868e96;font-size:13px;white-space:nowrap}.sh-miss{color:#b35c00}
.sh-fbox{flex:none;margin:6px 0 2px;padding:8px 12px 2px;background:#f8f9fa;border-radius:12px}
.sh-fbox .sf{margin:0;border-bottom:0;font-size:13px}.sh-fbox .sf .sfh{display:none}.sh-fbox .sf .sfr{margin:2px 0 4px}
#shell-home.f-on{overflow-y:auto}#shell-home.f-on .sh-body{flex:none;overflow:visible;min-height:auto}
.sh-filter .sh-fjump{width:100%;border:0;background:none;font-family:inherit;text-align:left;cursor:pointer}
.sh-filter .sh-fjump::after{content:"›";margin-left:auto;color:#adb5bd;font-size:16px}
/* the creek list (map_list.js) open: the sheet is the filters and the list */
#shell-home.cl-on .sh-more,#shell-home.cl-on .sh-body,#shell-home.cl-on .fl-box{display:none!important}
#shell-home.cl-on{overflow:hidden;padding-bottom:0}#shell-home.cl-on.f-on{overflow-y:auto}#shell-home.cl-on.f-on .cl-box{flex:none}#shell-home.cl-on.f-on .cl-rows{overflow:visible}
@media (max-width:640px){#shell-home.cl-on{height:52vh}#shell-home.cl-on.open{height:calc(100% - var(--top) - 60px)}
  .sh-lbtn~.sh-fnone:not(.sh-miss){display:none}
  #shell-home.cl-on .sh-status,#shell-home.cl-on .sh-sub,#shell-home.cl-on .sh-chips,#shell-home.cl-on #shell-keys{display:none}}
.fl-r{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid #f1f3f5;cursor:pointer}.fl-r img{width:28px;height:28px;flex:none}
.fl-r b{display:block;font-size:14px}.fl-r small{color:#6c757d;font-size:12.5px}.fl-r small.warn{display:block;color:#a61e4d}.fl-d{margin-left:auto;color:#495057;font-size:13px;white-space:nowrap}
/* Directions: Google Maps, Apple Maps or the trailhead's coordinates (dirPick) */
#sh-dir{position:fixed;inset:0;z-index:19;background:rgba(0,0,0,.32);display:flex;align-items:flex-end;justify-content:center}
#sh-dir[hidden]{display:none}
#sh-dir .dbox{background:#fff;width:100%;max-width:420px;box-sizing:border-box;border-radius:16px 16px 0 0;padding:14px 16px calc(12px + env(safe-area-inset-bottom));
  font:15px system-ui,sans-serif;color:#1d2329;box-shadow:0 -3px 16px rgba(0,0,0,.25)}
@media (min-width:641px){#sh-dir{align-items:center}#sh-dir .dbox{border-radius:16px}}
#sh-dir .dhd{font-weight:600;font-size:16px;margin:2px 0 4px}
#sh-dir .dopt{display:flex;align-items:center;gap:12px;width:100%;box-sizing:border-box;min-height:50px;padding:0 14px;margin-top:8px;border:1px solid #dee2e6;
  border-radius:12px;background:#fff;color:#1d2329!important;font:600 16px system-ui,sans-serif;text-decoration:none;cursor:pointer}
#sh-dir .dopt .shi{width:22px;height:22px;color:#1864ab}#sh-dir .dopt.last{border-color:#1864ab;background:#e7f0fb}
#sh-dir .dopt small{margin-left:auto;font-weight:400;font-size:12px;color:#6c757d}
#sh-dir .dll{margin-top:12px;padding:9px;text-align:center;font:600 17px ui-monospace,Menlo,monospace;background:#f1f3f5;border-radius:8px;
  -webkit-user-select:all;user-select:all;-webkit-touch-callout:default}
#sh-dir .dno{display:block;width:100%;min-height:44px;margin-top:6px;border:0;background:none;color:#495057;font:15px system-ui,sans-serif;cursor:pointer}
.fall-card .fall-swim.swim,.fall-card .fall-swim.likely{background:#e3fafc}.fall-card .fall-swim.swim b{color:#0b7285}.fall-card .fall-swim.possible{background:#e3fafc}.fall-card .fall-found{background:#f1f3f5;color:#343a40}.pool-ring{width:22px;height:22px;border-radius:50%;border:3px solid #0c8599;background:rgba(12,133,153,.18);box-shadow:0 0 0 2px #fff}
.fall-card .fall-note{margin-top:10px;color:#343a40}.fall-card .fall-src{margin-top:6px}
.drop-card .sh-name img{vertical-align:-3px}.drop-card .drop-pts{margin:8px 0 0;padding-left:18px;color:#343a40}.drop-card .drop-pts li{margin:3px 0}.drop-card .drop-more{margin-top:8px}.drop-card .drop-more summary{cursor:pointer;color:#1971c2}.drop-card .drop-more .dm{margin-top:4px;line-height:1.45}
#shell-toast{position:fixed;z-index:20;left:50%;transform:translateX(-50%);top:calc(var(--top) + 60px);background:#1d2329;color:#fff;border-radius:18px;padding:8px 14px;font:14px system-ui,sans-serif}
/* a touch screen: the small buttons of the modules (map_tools, map_gauges, map_specs, offline) a fingertip high */
@media (pointer:coarse){.shell .mt-btns button,.shell .mt-measure .mt-go{min-height:40px;padding-left:14px!important;padding-right:14px!important}
  .shell .mt-pin-tip button{min-width:36px;min-height:36px}.shell .gfav{min-height:40px;padding:8px 14px}
  .shell .mwh button{min-width:40px;height:40px}.shell .mwb{min-height:36px;padding:6px 12px}
  .shell .lknote .lkc{min-height:36px;padding:6px 10px}.shell .ofl button.ob{min-height:40px}}
/* the measure box with the notes (mapShell.init moves it there): it was fixed at their spot under the bar */
#shell-notes .mt-measure{position:static!important;margin:0!important;max-width:none}
/* phone: the map's own buttons at the top are the round ones on the right */
@media (max-width:640px){
  .shell .maplibregl-ctrl-top-left{display:none}
  .shell #layers.min{display:none}
  .shell #layers{position:fixed;left:0;right:0;bottom:0;top:auto;width:auto;max-height:calc(100% - var(--top) - 40px);height:86vh;
    border-radius:16px 16px 0 0;z-index:12;padding:12px 14px calc(10px + env(safe-area-inset-bottom));box-shadow:0 -3px 16px rgba(0,0,0,.25)}
  .shell #layers .tg{width:34px;height:34px;border-radius:17px;font-size:20px}
  .shell #layers label.li{font-size:14px}
  .shell #shell-home .di{min-height:36px}
}
/* desktop: a sidebar on the left, the map beside it */
@media (min-width:641px){
  body.shell{--sheet:0px}
  .shell #map{position:absolute;left:380px;right:0;top:0;bottom:0;height:auto;width:auto}
  #shell-side{position:fixed;z-index:6;left:0;top:0;bottom:0;width:380px;background:#fff;box-shadow:2px 0 12px rgba(0,0,0,.14);display:flex;flex-direction:column}
  #shell-top{position:static;margin:12px 12px 6px;box-shadow:none;background:#f1f3f5;flex:none}
  #shell-results{position:absolute;top:66px;left:12px;right:12px}
  #shell-notes{position:static;margin:0 12px;flex:none}
  #shell-notes>*{box-shadow:none;background:#e7f0fb}
  #shell-home.sh-sheet{position:static;box-shadow:none;border-radius:0;max-height:none;flex:1;min-height:0;padding:6px 18px 12px}
  #shell-home .sh-grab,#shell-home .sh-more{display:none}
  #shell-home .sh-body{display:block!important;flex:1}
  #shell-home .fl-rows,#shell-home.open .fl-rows{max-height:max(240px,calc(100vh - 330px));overflow-y:auto}
  #shell-fabs{display:none}
  .sh-chips,.sh-fbar{flex-wrap:wrap;overflow:visible}
  #shell-hint{left:calc(50% + 190px);bottom:auto;top:42%}
  #shell-hint::after{display:none}
  .shell .maplibregl-popup.sh-pop{left:0;top:0;bottom:0;right:auto;width:380px}
  .shell .sh-pop .maplibregl-popup-content{height:100vh!important;max-height:none!important;border-radius:0;box-shadow:2px 0 12px rgba(0,0,0,.14);padding-top:10px}
  .shell .sh-pop .sh-grab{display:none}
  .shell .mt-measure{left:396px}
  .shell #shell-top .sh-to2d{font:600 12px system-ui,sans-serif;color:#1864ab;text-decoration:none;white-space:nowrap;padding:0 8px}
}
@media (max-width:640px){.shell #shell-top .sh-to2d{display:none}}
`;
    document.head.appendChild(st);
  }

  // ---- small helpers ----
  let toastT = 0;
  function toast(text) {
    let t = document.getElementById("shell-toast");
    if (!t) { t = make("div"); t.id = "shell-toast"; document.body.appendChild(t); }
    t.textContent = text; t.hidden = false;
    clearTimeout(toastT); toastT = setTimeout(() => { t.hidden = true; }, 2200);
  }
  // a layer switch of the page's own (its handlers do the work); on: true, false or toggle
  const sw = id => $(`#layers input[data-o="${id}"]`);
  const setSw = (id, on) => { const c = sw(id); if (c && c.checked !== on) c.click(); };
  const mins = m => m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60 ? (m % 60) + " min" : ""}`.trim();
  const apple = /iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent) && !/Android/.test(navigator.userAgent);
  // only the trailhead's coordinates go to the maps app
  const dirUrl = (lat, lon) => {
    const ll = `${(+lat).toFixed(5)},${(+lon).toFixed(5)}`;
    return apple ? `https://maps.apple.com/?daddr=${ll}&dirflg=d` : `https://www.google.com/maps/dir/?api=1&destination=${ll}&travelmode=driving`;
  };
  // Directions (the user, 2026-12-02: "for the driving directions i want the option to open in google maps, apple maps,
  // and also just give/copy the coordinates"): a tap on any Directions button (a.sh-go with the trailhead in data-ll; its
  // href stays the one-app link above) opens this chooser. The choice last made comes first (localStorage, this device)
  const DIRK = "streams-dir-last";
  function dirPick(lat, lon, title) {
    const ll = `${(+lat).toFixed(5)}, ${(+lon).toFixed(5)}`, q = ll.replace(" ", "");
    let last = ""; try { last = localStorage.getItem(DIRK) || ""; } catch (e) { /* private mode */ }
    const opts = [["g", `https://www.google.com/maps/dir/?api=1&destination=${q}&travelmode=driving`, "Google Maps"],
      ["a", `https://maps.apple.com/?daddr=${q}&dirflg=d`, "Apple Maps"], ["c", "", "Copy coordinates"]]
      .sort((x, y) => (y[0] === last) - (x[0] === last));
    const COPY = '<svg class="shi" viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 00-1-1H5a1 1 0 00-1 1v10a1 1 0 001 1h3"/></svg>';
    let d = document.getElementById("sh-dir");
    if (!d) {
      d = make("div"); d.id = "sh-dir"; document.body.appendChild(d);
      d.addEventListener("click", e => { if (e.target === d || e.target.closest(".dno")) d.hidden = true; });
    }
    d.innerHTML = `<div class="dbox" role="dialog" aria-label="${esc(title)}"><div class="dhd">${esc(title)}</div>` +
      opts.map(([k, u, t]) => `<${u ? `a href="${u}" target="_blank" rel="noopener"` : `button type="button"`} class="dopt${k === last ? " last" : ""}" data-k="${k}">` +
        `${k === "c" ? COPY : ic("map")}${t}${k === last ? "<small>last used</small>" : ""}</${u ? "a" : "button"}>`).join("") +
      `<div class="dll">${ll}</div><button type="button" class="dno">Cancel</button></div>`;
    d.hidden = false;
    const box = d.querySelector(".dll");
    d.querySelectorAll(".dopt").forEach(b => b.addEventListener("click", () => {
      try { localStorage.setItem(DIRK, b.dataset.k); } catch (e) { /* private mode */ }
      if (b.dataset.k !== "c") { d.hidden = true; return; }
      const done = () => { d.hidden = true; toast(`Copied ${ll}`); };
      // no clipboard (an old phone, not https): the coordinates selected for a long-press
      const byHand = () => {
        const r = document.createRange(); r.selectNodeContents(box); const s = getSelection(); s.removeAllRanges(); s.addRange(r);
        let ok = false; try { ok = document.execCommand("copy"); } catch (e) { /* not allowed */ }
        if (ok) done(); else toast("Long-press the coordinates to copy them");
      };
      if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(ll).then(done, byHand); else byHand();
    }));
  }
  document.addEventListener("click", e => {
    const a = e.target.closest && e.target.closest("a.sh-go[data-ll]");
    if (a) { e.preventDefault(); const [la, lo] = a.dataset.ll.split(","); dirPick(la, lo, a.textContent.trim()); }
  }, true);

  let M = null, O = {}, home = null, popped = null, openOffline = () => {};

  // ---- the shortcuts: each a set of the page's own switches (on when all of them are) ----
  const CHIPS = [
    {k: "fish", icon: "fish", t: "Best trout water", ids: ["best"], mode: "f"},
    {k: "public", icon: "p", t: "Where you can fish", ids: ["pub-ps", "pub-pb", "pub-pp"]},      // map_public.js, where a map has it
    {k: "falls", icon: "drop", t: "Waterfalls &amp; swimming", ids: ["falls"]},
    {k: "access", icon: "p", t: "Parking &amp; trailheads", ids: ["poi-th", "poi-pk", "poi-ac"]},
    {k: "land", icon: "tree", t: "Public land", ids: ["land"]},
  ];
  function chips(box) {
    const live = CHIPS.map(c => Object.assign({}, c, {ids: c.ids.filter(sw)})).filter(c => c.ids.length);
    box.innerHTML = live.map(c => `<button type="button" class="sh-chip" data-k="${c.k}">${ic(c.icon)}${c.t}</button>`).join("");
    const sync = () => live.forEach(c => {
      const on = c.ids.every(id => sw(id).checked) && (!c.mode || ($(`#modes button[data-m="${c.mode}"]`) || {}).classList?.contains("on"));
      $(`.sh-chip[data-k="${c.k}"]`, box).classList.toggle("on", on);
    });
    box.addEventListener("click", e => {
      const b = e.target.closest(".sh-chip");
      if (!b) return;
      const c = live.find(x => x.k === b.dataset.k), on = !b.classList.contains("on");
      c.ids.forEach(id => setSw(id, on));
      if (c.k === "falls" && on) setTimeout(fallsFrame);     // once the list is in and the sheet has its height
      if (c.mode) { const m = $(`#modes button[data-m="${on ? c.mode : "d"}"]`); if (m) m.click(); }
      sync();
    });
    $("#layers").addEventListener("change", sync);
    $("#modes") && $("#modes").addEventListener("click", () => setTimeout(sync));
    sync();
  }

  // ---- Map layers: the panel's pieces by purpose ----
  const GROUPS = [
    ["streams", "map", "Streams &amp; lakes", ["streams", "basins", "lakes", "lake_depth"]],
    ["public", "p", "Where the public can fish", ["pub-ps", "pub-pb", "pub-pp"]],
    ["fish", "fish", "Fish", ["best", "wild_trout_waters", "trout", "gauges", "barriers"]],
    ["falls", "drop", "Waterfalls &amp; swimming", ["G:drops"]],
    ["access", "boot", "Getting there", ["pct", "G:trails", "G:roads", "closures", "closures-fire", "poi-th", "poi-pk", "poi-ac", "poi-bt"]],
    ["land", "tree", "Land &amp; signal", ["land", "cpad_restricted", "non_fs_land", "wilderness", "fires", "bedrock", "cell"]],
  ];
  function regroup() {
    const panel = $("#layers"), pb = $(".pb", panel), ov = $("#overlays"), falls = sw("falls");
    const ttl = $(".ph b", panel);
    if (ttl) ttl.textContent = "Map layers";
    // each entry: a switch's label, or a group of switches (.grp: all drops, all trails, all roads)
    const entry = key => key.startsWith("G:") ? (($(`input[data-g="${key.slice(2)}"]`, ov) || {}).closest?.(".grp"))
                                              : (($(`input[data-o="${key}"]`, ov) || {}).closest?.("label"));
    const used = new Set();
    const groups = GROUPS.map(([k, icon, t, keys]) => {
      const g = make("div", "sh-grp"); g.dataset.g = k;
      g.innerHTML = `<div class="sh-gt">${ic(icon)}${t}</div>`;
      keys.forEach(key => {
        const e = entry(key);
        if (!e || used.has(e) || (e.closest(".grp") && e.closest(".grp") !== e && key !== "falls")) return;
        used.add(e); g.appendChild(e);
        const left = key === "closures" && window.placeSay && O.D ? placeSay.closuresLeft(O.D.closures_out, O.D.closures_fetched) : "";
        if (left) g.insertAdjacentHTML("beforeend", left);
      });
      return g;
    }).filter(g => g.children.length > 1);
    // a map built with 05f_falls.py (falls-finder-v2) has no drop layers, so no drops group: its waterfalls switch is
    // the section's only entry, in the section's place (after Fish)
    if (falls && !groups.some(g => g.dataset.g === "falls") && !used.has(falls.closest("label"))) {
      const g = make("div", "sh-grp"); g.dataset.g = "falls";
      g.innerHTML = `<div class="sh-gt">${ic("drop")}Waterfalls &amp; swimming</div>`;
      const fl = falls.closest("label");
      used.add(fl); g.appendChild(fl);
      const at = groups.findIndex(x => x.dataset.g === "access");
      groups.splice(at < 0 ? groups.length : at, 0, g);
    }
    // waterfalls: the known falls as a switch of their own at the top (a twin of the one in the drops group, which
    // keeps its "all drops & waterfalls" switch), the drop types folded under it
    const fg = groups.find(g => g.dataset.g === "falls");
    if (fg && falls && fg.querySelector(".grp")) {
      const twin = make("label", "li", `<input type="checkbox"><span class="sym">${(falls.closest("label").querySelector(".sym") || {}).innerHTML || ""}</span>Waterfalls &amp; swimming holes`);
      const tc = twin.querySelector("input");
      tc.checked = falls.checked;
      tc.addEventListener("change", () => { if (falls.checked !== tc.checked) falls.click(); });
      falls.addEventListener("change", () => { tc.checked = falls.checked; });
      fg.insertBefore(twin, fg.children[1]);
      const dg = fg.querySelector(".grp");
      if (dg) {
        const lab = dg.querySelector(":scope > label");
        if (lab) [...lab.childNodes].forEach(n => { if (n.nodeType === 3 && /drops/i.test(n.textContent)) n.textContent = "All drops found in the terrain"; });
        const gm = dg.querySelector(".gm"), n = gm ? gm.querySelectorAll("label").length : 0;
        if (gm) {
          gm.classList.add("sh-fold");
          const b = make("button", "sh-types", `Show the ${n} kinds ›`); b.type = "button";
          b.addEventListener("click", () => { const f = gm.classList.toggle("sh-fold"); b.textContent = f ? `Show the ${n} kinds ›` : "Hide the kinds"; });
          dg.appendChild(b);
        }
      }
    }
    // base map and terrain, folded
    const base = make("details", "sh-grp"); base.innerHTML = `<summary><div class="sh-gt">${ic("globe")}Base map &amp; terrain<span class="sh-v"></span></div></summary>`;
    const relief = entry("relief");
    [...pb.children].filter(c => c.id === "terr2d" || c.id === "terr3d" || c.id === "bases" || (c.classList.contains("sec") && /terrain|basemap/i.test(c.textContent)))
      .forEach(c => { if (c.classList.contains("sec")) c.remove(); else base.appendChild(c); });
    if (relief) { used.add(relief); base.appendChild(relief); }
    const baseV = () => { const r = $("input[name=base]:checked"); base.querySelector(".sh-v").textContent = r ? r.closest("label").textContent.replace(/\s*\(.*\)$/, "") : ""; };
    base.addEventListener("change", baseV); baseV();
    // everything else (and any layer added later), folded under "More layers"
    const more = make("details", "sh-grp"); more.innerHTML = `<summary><div class="sh-gt">${ic("layers")}More layers<span class="sh-v"></span></div></summary>`;
    [...ov.children].forEach(c => { if (!used.has(c)) more.appendChild(c); });
    more.querySelector(".sh-v").textContent = `${more.querySelectorAll("label.li").length}`;
    // the filters themselves are in the sheet (filters below): here a way to them, with what they show
    const sf = $(".sf", pb), filt = make("div", "sh-grp sh-filter");
    filt.innerHTML = `<button type="button" class="sh-gt sh-fjump">${ic("filter")}Filter creeks<span class="sh-v"></span></button>`;
    $(".sh-fjump", filt).addEventListener("click", () => {
      if (!panel.classList.contains("min")) { const t = $(".tg", panel); if (t) t.click(); }
      openFilters();
    });
    const note = $(".sfnote");
    const filtV = () => { const t = note && !note.hidden && note.textContent.trim(); filt.querySelector(".sh-v").textContent = t ? "on" : allShown(); };
    document.addEventListener("creeks-missing", filtV);
    if (note) new MutationObserver(filtV).observe(note, {childList: true, subtree: true, attributes: true, characterData: true});
    filtV();
    // the old section heads go; what the offline tool put in the panel moves to the menu
    const ofl = [], after = [...pb.children].slice([...pb.children].indexOf(ov) + 1);
    after.forEach(c => ofl.push(c));
    $$(".sec", pb).forEach(c => c.remove());
    ov.remove();
    pb.prepend(...[sf ? filt : null, ...groups, base, more.querySelector("label") ? more : null].filter(Boolean));
    return ofl;
  }

  // ---- the menu ----
  function menu(ofl) {
    const D = O.D, lbl = (D && D.lbl) || {};
    const scrim = make("div"); scrim.id = "shell-scrim"; scrim.hidden = true;
    const m = make("nav"); m.id = "shell-menu"; m.hidden = true; m.setAttribute("aria-label", "Menu");
    const title = (lbl.title || document.title).replace(/ · [23]D$/, "");
    m.innerHTML = `<button type="button" class="sh-x" aria-label="Close the menu">${ic("x")}</button><h2>Stream maps</h2><div class="sh-sub">${esc(title)}</div>` +
      `<label class="sh-mi sh-goto">${ic("globe")}<span>Go to another area</span></label>` +
      `<button type="button" class="sh-mi sh-all">${ic("map")}<span>Map of all areas</span></button>` +
      `<a class="sh-mi sh-dim" href="#">${ic("layers")}<span></span></a>` +
      `<button type="button" class="sh-mi sh-mw">${ic("star")}<span>Saved places<small>And your fishing log, and a letter to a landowner</small></span></button>` +
      `<details class="sh-oflw"><summary class="sh-mi">${ic("dl")}<span>Save for offline<small class="sh-oflst" hidden></small></span></summary><div class="sh-ofl"></div></details>` +
      `<button type="button" class="sh-mi sh-meas">${ic("ruler")}<span>Measure a distance or area</span></button>` +
      `<a class="sh-mi" href="profiles.html">${ic("prof")}<span>Creek profiles</span></a>` +
      `<a class="sh-mi" href="../credits.html">${ic("info")}<span>Data sources &amp; credits</span></a>` +
      (window.mapReport ? `<button type="button" class="sh-mi sh-rep">${ic("msg")}<span>Report or request something</span></button>` : "") +
      (window.mapState ? `<button type="button" class="sh-mi sh-reset">${ic("x")}<span>Reset the map<small>Its view, layers, colours and filters back to how it first opens</small></span></button>` : "");
    document.body.append(scrim, m);
    const open = () => { m.hidden = false; scrim.hidden = false; };
    const close = () => { m.hidden = true; scrim.hidden = true; };
    scrim.addEventListener("click", close);
    $(".sh-x", m).addEventListener("click", close);
    // Escape closes what is on top: the menu, else a popup (its sheet or side panel), else the open Map layers panel
    document.addEventListener("keydown", e => {
      if (e.key !== "Escape" || e.defaultPrevented || /^(INPUT|SELECT|TEXTAREA)$/.test((e.target || {}).tagName || "")) return;
      const lay = $("#layers");
      if (!m.hidden) close();
      else if (popped) popped.remove();
      else if (lay && !lay.classList.contains("min")) { const t = $(".tg", lay); if (t) t.click(); }
    });
    const asel = document.getElementById("areasel");
    if (asel) { asel.title = "Go to another area"; $(".sh-goto", m).appendChild(asel); asel.addEventListener("change", close); }
    else $(".sh-goto", m).remove();
    $(".sh-all", m).addEventListener("click", () => { if (asel) { asel.value = "*"; asel.dispatchEvent(new Event("change")); } else location.href = "../index.html"; });
    // the 2D/3D switch: the page's own link (it keeps the view and the layers on it), mirrored
    const to2d = document.getElementById("to2d"), dim = $(".sh-dim", m);
    if (to2d) mirror(dim, () => { dim.querySelector("span").textContent = O.FLAT ? "Open the 3D map" : "Open the flat (2D) map"; }).addEventListener("click", close);
    else dim.remove();
    const mw = $(".mwbtn");
    if (mw) $(".sh-mw", m).addEventListener("click", () => { close(); mw.click(); });
    else $(".sh-mw", m).remove();
    const host = $(".sh-ofl", m);
    if (ofl.length) ofl.forEach(c => host.appendChild(c)); else $(".sh-oflw", m).remove();
    const mt = $(".mt-go");
    if (mt) $(".sh-meas", m).addEventListener("click", () => { close(); mt.click(); });
    else $(".sh-meas", m).remove();
    if (window.mapReport) $(".sh-rep", m).addEventListener("click", () => { close(); mapReport.open && mapReport.open(); });
    if (window.mapState) $(".sh-reset", m).addEventListener("click", () => mapState.reset());
    openOffline = () => { const d = $(".sh-oflw", m); if (!d) return; open(); d.open = true; d.scrollIntoView({block: "nearest"}); };
    return open;
  }

  // ---- the home sheet / sidebar ----
  function setSheet() {
    const h = narrow() ? (popped ? 0 : home.getBoundingClientRect().height) : 0;
    if (narrow() && !home.classList.contains("cl-on") && !!shKept().open !== home.classList.contains("open")) shKeep({open: home.classList.contains("open")});
    document.body.style.setProperty("--sheet", Math.round(h) + "px");
    // a sheet drawn up over the notes under the search bar (the creek list, the open filters): they step aside (its filter chips say the same)
    notes.classList.remove("sh-under");
    notes.classList.toggle("sh-under", narrow() && (home.classList.contains("cl-on") && home.classList.contains("open") || !!h && notes.getBoundingClientRect().bottom > innerHeight - h));
    // a sheet tall enough (the falls list, the keys) to put the scale and credits over the round buttons hides them
    const fb = document.getElementById("shell-fabs");
    document.body.classList.toggle("sh-tall", !!(h && fb && fb.getBoundingClientRect().bottom + 56 > window.innerHeight - h));
    // a round button the sheet has grown up to (the filters or the falls list open, the sheet opened) steps aside
    if (fb) [...fb.children].forEach(c => { c.style.visibility = narrow() && c.getBoundingClientRect().bottom > innerHeight - h - 6 ? "hidden" : ""; });
  }
  // The bar at the top, built as soon as the page is read, before the map: the map search (map_search.js) mounts its
  // box in #shell-search and its results in #shell-results when it starts, which is before mapShell.init. Until it
  // does, the area's name stands there and opens the menu.
  let side = null, top = null, results = null, notes = null;
  function bar() {
    if (side) return;
    style();
    document.body.classList.add("shell");
    side = make("div"); side.id = "shell-side";
    top = make("div"); top.id = "shell-top";
    top.innerHTML = `<button type="button" class="sh-menu" aria-label="Menu">${ic("menu")}</button>` +
      `<div id="shell-search"><button type="button" class="sh-area" title="Go to another area">${esc(document.title.replace(/ · [23]D$/, ""))} ▾</button></div>`;
    results = make("div"); results.id = "shell-results";
    notes = make("div"); notes.id = "shell-notes";
    side.append(top, results, notes);
    document.body.appendChild(side);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bar); else bar();
  function homeSheet(openMenu) {
    const D = O.D, lbl = (D && D.lbl) || {};
    const title = (lbl.title || document.title).replace(/ · [23]D$/, "");
    bar();
    const area = $(".sh-area", top);
    if (area) { area.textContent = title + " ▾"; area.addEventListener("click", openMenu); }
    const to2d = document.getElementById("to2d");
    if (to2d) { to2d.classList.add("sh-to2d"); top.appendChild(to2d); }
    $(".sh-menu", top).addEventListener("click", openMenu);
    $$("#layers > .sfnote, #layers > .lknote").forEach(n => notes.appendChild(n));
    home = make("section", "sh-sheet"); home.id = "shell-home";
    if (narrow() && shKept().open) home.classList.add("open");      // as it was left (shKeep in setSheet)
    home.innerHTML = `<div class="sh-grab" role="button" aria-label="Show more"></div>` +
      `<div class="sh-status" hidden></div><div class="sh-sub">Show on the map</div><div class="sh-chips"></div>` +
      `<div class="sh-fbar" hidden></div><div class="sh-fbox" hidden></div><div id="shell-keys"></div>` +
      `<button type="button" class="sh-more">Colours, legend &amp; drainages ›</button><div class="sh-body"></div>`;
    const body = $(".sh-body", home);
    ["modes", "key", "asof"].forEach(id => { const e = document.getElementById(id); if (e) body.appendChild(e); });
    // The keys of the layers that bring one (map_land.js: who owns the land; map_coverage.js: cell signal and its
    // carrier picker) go under the shortcuts, in sight with the sheet folded: they went into the old legend, hidden
    // here, so the land colours had no key and the coverage was stuck on "Any carrier" (2026-12-01). One made
    // already (a layer the link turned on) comes along.
    $$("#legend .pb .landkey, #legend .pb .cellkey, #legend .pb .pubkey").forEach(k => $("#shell-keys", home).appendChild(k));
    side.appendChild(home);
    chips($(".sh-chips", home));
    filters();
    list();
    const toggle = () => { home.classList.toggle("open"); setSheet(); };
    $(".sh-grab", home).addEventListener("click", toggle);
    $(".sh-more", home).addEventListener("click", toggle);
    // a drag on the handle: up opens, down folds
    let y0 = null;
    $(".sh-grab", home).addEventListener("pointerdown", e => { y0 = e.clientY; });
    addEventListener("pointerup", e => {
      if (y0 == null) return;
      const dy = e.clientY - y0; y0 = null;
      if (Math.abs(dy) > 25) { home.classList.toggle("open", dy < 0); setSheet(); }
    });
    new ResizeObserver(setSheet).observe(home);
    addEventListener("resize", setSheet);
    // a drainage tapped in the list flies to it: the sheet folds to show the map
    body.addEventListener("click", e => { if (narrow() && e.target.closest(".di:not(.nb)")) { home.classList.remove("open"); setSheet(); } });
    document.addEventListener("shell-search-focus", () => { home.classList.remove("open"); if (popped) popped.remove(); setSheet(); });
  }

  // ---- the creek filters, one tap from the sheet (the user, 2026-12-01: "i want the filter for fish score and mean flow
  // and drainage to be easier to access, as of now its hidden and i have to click into two different menus to see it") --
  // Under the shortcuts, "Filter creeks" (with how many filters are on) opens the filters of map_filter.js (fish score,
  // drainage, mean flow, trout species) in place, and folds them again; beside it a chip for each filter that is on, its ×
  // taking that one off, and "Clear all" while two or more are. The note under the search bar ("Streams filtered: …")
  // and "Filter creeks" in Map layers open the same place.
  let openFilters = () => {};
  // with no filter on: every creek is shown, unless some here couldn't be loaded (lib/streams/onemap.js)
  const missing = () => !!(window.StreamsOne && StreamsOne.missing && StreamsOne.missing()), allShown = () => missing() ? "creeks missing here" : "all creeks shown";
  function filters() {
    const sf = $(".sf"), bar = $(".sh-fbar", home), box = $(".sh-fbox", home), F = window.streamFilter;
    if (!sf || !F || !F.active) return;
    box.appendChild(sf);
    bar.hidden = false;
    const sync = () => {
      const a = F.active();
      bar.innerHTML = listChip() + `<button type="button" class="sh-chip sh-fbtn${a.length ? " on" : ""}" aria-expanded="${!box.hidden}">` +
        `${ic("filter")}Filter creeks${a.length ? `<span class="sh-fn">${a.length}</span>` : ""}<span class="sh-fv">›</span></button>` +
        a.map((x, i) => `<span class="sh-fp">${esc(x.t)}<button type="button" data-i="${i}" aria-label="Take off ${esc(x.t)}">${ic("x")}</button></span>`).join("") +
        (a.length > 1 ? `<button type="button" class="sh-fclr">Clear all</button>` : "") +
        (a.length ? "" : `<span class="sh-fnone${missing() ? " sh-miss" : ""}">${allShown()}</span>`);
      setSheet();
    };
    const show = on => { box.hidden = !on; home.classList.toggle("f-on", on); sync(); };
    bar.addEventListener("click", e => {
      const x = e.target.closest(".sh-fp button");
      if (x) { const f = F.active()[+x.dataset.i]; if (f) F.update(f.off); return; }
      if (e.target.closest(".sh-fclr")) { F.clear(); return; }
      if (e.target.closest(".sh-fbtn")) show(box.hidden);
      if (e.target.closest(".sh-lbtn")) creekList.toggle();
    });
    document.addEventListener("streamfilter", sync);
    document.addEventListener("creeks-missing", sync);
    document.addEventListener("creeklist", sync);
    openFilters = () => {
      if (popped) popped.remove();
      show(true);
      requestAnimationFrame(() => bar.scrollIntoView({block: "nearest"}));
    };
    // the note's tap opens the filters here (its own handler would open Map layers)
    notes.addEventListener("click", e => { if (e.target.closest(".sfnt")) { e.stopPropagation(); openFilters(); } }, true);
    sync();
  }

  // ---- the creek list with its numbered pins (map_list.js), under the filters: "List creeks" beside "Filter creeks".
  // While it is open a phone's sheet is the filters and the list, half the screen or (dragged up) all of it ----
  const hasList = () => !!(window.creekList && creekList.has(O.D) && window.streamFilter);
  const listChip = () => hasList() ? `<button type="button" class="sh-chip sh-lbtn${creekList.on() ? " on" : ""}" aria-pressed="${creekList.on()}">${ic("list")}List creeks</button>` : "";
  function list() {
    if (!hasList()) return;
    let was = false;
    creekList.mount({map: M, host: $(".sh-fbox", home), col: fsCol, mins, ic, narrow, toast, isolate: O.isolate,
      from: String((O.D.home || {}).label || "the start").replace(/^\d{5}\s+|\s*\(.*$/g, ""),
      open: (ll, p, id) => O.open(ll, null, "streams", p, id),
      room: () => narrow() ? [Math.max(0, $("#shell-top").getBoundingClientRect().bottom - M.getContainer().getBoundingClientRect().top),
                              home.getBoundingClientRect().height] : [0, 0],
      // (half the screen when it opens; closed, the sheet is as it was before)
      changed: on => { if (home.classList.contains("cl-on") !== on) { if (on) was = home.classList.contains("open");
        home.classList.toggle("open", !on && was); home.classList.toggle("cl-on", on); } setSheet(); }});
  }

  // A link that stands for the page's own 2D/3D link (#to2d, which keeps the view and the layers on it): a click on it is
  // one on that link, which turns the map in place (lib/streams/onemap.js); name() words it for the map as it is
  const mirrors = [];
  function mirror(a, name) {
    const to2d = document.getElementById("to2d"), look = () => { name(); a.href = to2d.href; };
    mirrors.push(look); look();
    M.on("moveend", look);
    a.addEventListener("click", e => { if (!(e.metaKey || e.ctrlKey || e.shiftKey)) { e.preventDefault(); to2d.click(); } });
    return a;
  }

  // ---- the round buttons (phone) ----
  function fabs() {
    const f = make("div"); f.id = "shell-fabs";
    const lay = make("button", "sh-fab", ic("layers")); lay.type = "button"; lay.setAttribute("aria-label", "Map layers"); lay.title = "Map layers";
    const panel = $("#layers"), tg = $(".tg", panel);
    lay.addEventListener("click", () => { if (panel.classList.contains("min")) tg.click(); });
    f.appendChild(lay);
    const to2d = document.getElementById("to2d");
    if (to2d) {
      const d = make("a", "sh-fab");
      mirror(d, () => { d.textContent = O.FLAT ? "3D" : "2D"; d.title = O.FLAT ? "3D map" : "Flat map"; });
      f.appendChild(d);
    }
    // the satellite picture and back to the map as it was, in one tap (of Andrew's wishes, 2026-12-30); all the backgrounds stay in Map layers
    const pics = $$("input[name=base]"), sat = pics.find(r => r.value === "sat");
    if (sat) {
      const b = make("button", "sh-fab sh-sat", ic("sat")); let was = "";
      const look = () => { b.classList.toggle("on", sat.checked); b.setAttribute("aria-pressed", String(sat.checked)); b.title = sat.checked ? "Back to the map" : "Satellite picture";
        b.setAttribute("aria-label", b.title); };
      b.type = "button";
      b.addEventListener("click", () => { const now = pics.find(r => r.checked);
        if (!sat.checked) was = now ? now.value : "";
        (sat.checked ? pics.find(r => r.value === was && r !== sat) || pics.find(r => r !== sat) : sat).click(); look(); });
      pics.forEach(r => r.addEventListener("change", look));
      look(); f.appendChild(b);
    }
    const geo = $(".maplibregl-ctrl-geolocate");
    if (geo) f.appendChild(geo.closest(".maplibregl-ctrl-group") || geo);
    const mw = $(".mwbtn");
    if (mw) f.appendChild(mw.closest(".maplibregl-ctrl-group") || mw);
    document.body.appendChild(f);
  }

  // ---- the map's credits on a phone: folded to their ⓘ ----
  // MapLibre's compact credits box opens itself as the map starts (and again as the credits text comes in) and folds
  // only at the first drag: on a phone it stood open over the lower map at first load. It is folded whenever it opens
  // without a tap of the user's; the ⓘ opens it, and the menu's "Data sources & credits" has the full page.
  function foldCredits() {
    const a = $(".maplibregl-ctrl-attrib");
    if (!a) return;
    let tapped = 0;
    a.addEventListener("click", () => { tapped = Date.now(); }, true);
    const fold = () => {
      if (narrow() && Date.now() - tapped > 800 && a.classList.contains("maplibregl-compact-show")) a.classList.remove("maplibregl-compact-show");
    };
    new MutationObserver(fold).observe(a, {attributes: true, attributeFilter: ["class"]});
    fold();
  }

  // ---- the first visit's hint ----
  function hint() {
    const KEY = "streams.shell.hint.v1";
    try { if (localStorage.getItem(KEY)) return; } catch (e) { return; }
    if (!StreamsOne.first("hint")) return;                   // (onemap.js: the map goes on from region to region)
    const h = make("div", null, `Tap any creek to see its fish score and the way in<button type="button">Got it</button>`);
    h.id = "shell-hint";
    const done = () => { h.remove(); try { localStorage.setItem(KEY, "1"); } catch (e) { /* private mode */ } };
    h.querySelector("button").addEventListener("click", done);
    document.addEventListener("shell-popup", done, {once: true});
    document.addEventListener("shell-search-focus", done, {once: true});
    document.addEventListener("creeklist-open", done, {once: true});
    document.body.appendChild(h);
  }

  // ---- a stream's popup as a card ----
  const rowOf = (tbl, lab) => [...tbl.rows].find(r => r.cells.length > 1 && r.cells[0].textContent.trim() === lab);
  function trip(acc) {
    const d = /Drive (\d+) min(?: \(([\d,.]+) mi\))?/.exec(acc || "");
    // the legs in the route's order: "walk the bike 4 min → bike 12 min → hike 36 min" (approach_routes.py)
    const legs = [...(acc || "").matchAll(/\b(walk the bike|bike|hike|walk|paddle)\s+(\d+)\s*min/g)].filter(l => +l[2] > 0);
    if (!d && !legs.length) return "";
    return (d ? `<span>${ic("car")}${mins(+d[1])} drive${d[2] ? ` (${d[2]} mi)` : ""}</span>` : "") +
      legs.map(l => `<span>${ic(l[1] === "bike" ? "bike" : "boot")}${l[1]} ${mins(+l[2])}</span>`).join("");
  }
  // Are trout proven here, and who may fish it (2026-12-28; under the card's first two questions since 2026-12-30). From creekfacts.py's pf
  // (the trout records in short) and la (whose land the banks are). "No survey here yet" is said as what it is, no bad sign.
  // t: the sentence; s: the same in short for the card's row "Trout?" [its dot, the word, the rest] (map_rows.js), beside it so that the two
  // never say different things; near, less: the find along the creek and the DNA test that a row of a likely creek keeps
  const yr = y => y ? ` (${y})` : "";
  function proofWords(p) {
    const q = {}, name = c => window.streamFilter && streamFilter.speciesName ? streamFilter.speciesName(c) : "";
    // brook trout, brown trout -> "brook and brown trout"
    const join = cs => { const ns = [...cs].map(name).filter(Boolean), t = ns.length > 1 && ns.every(n => / trout$/.test(n));
      const xs = t ? ns.map(n => n.replace(/ trout$/, "")) : ns;
      return (xs.length > 1 ? xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1] : xs[0] || "") + (t ? " trout" : ""); };
    (p.pf || "").split(",").forEach(t => { if (t) q[t[0]] = t.slice(1); });
    const none = q.x ? `a ${q.x} survey found none` : "", up = s => s.replace(/^./, m => m.toUpperCase()), low = s => s.replace(/^./, m => m.toLowerCase());
    const Up = cs => up(join(cs) || "trout"), wild = p.tk && window.troutKinds && troutKinds.allWild ? cs => troutKinds.allWild(p, cs) : () => false;
    if (q.f) return {good: true, s: none ? ["maybe", "Not sure.", `${Up(q.f.slice(4))} in ${q.f.slice(0, 4)}, none in ${q.x}`]
        : ["yes", "Yes.", `${wild(q.f.slice(4)) ? "Wild " + low(Up(q.f.slice(4))) : Up(q.f.slice(4))} found, ${q.f.slice(0, 4)}` + ("k" in q ? "; also stocked" : "")], t: `Trout proven here: ${join(q.f.slice(4)) || "trout"}, ${q.f.slice(0, 4)} survey` + (none ? `; ${none}` : "") + ("k" in q ? "; also stocked" : "")};
    // trout DNA in the water, with no fish in hand since: said as that. A test or a search that found none of a kind lists nothing
    if (q.d) return {s: none ? ["maybe", "Not sure.", `${Up(q.d.slice(4))} DNA in ${q.d.slice(0, 4)}; ${none}`] : ["maybe", "Likely.", `${Up(q.d.slice(4))} DNA in the water, ${q.d.slice(0, 4)}` + ("k" in q ? "; also stocked" : "")], t: `Trout DNA in the water: ${join(q.d.slice(4)) || "trout"}, ${q.d.slice(0, 4)}` + (none ? `; ${none}` : "") + ("w" in q || "m" in q ? `; listed as ${"w" in q ? "wild " : ""}trout water` : "") + ("k" in q ? "; also stocked" : "")};
    const kinds = s => [...s.slice(4)].length ? join(s.slice(4)) : "trout";
    const less = q.t ? `a ${q.t.slice(0, 4)} DNA test found no ${kinds(q.t)}` : q.l ? `a ${q.l.slice(0, 4)} search found no ${kinds(q.l)}` : "";
    // (the test in short: "no brook trout DNA in 2020")
    const brief = q.t ? `no ${kinds(q.t)} DNA in ${q.t.slice(0, 4)}` : q.l ? `no ${kinds(q.l)} seen in ${q.l.slice(0, 4)}` : "", seen = `seen here${q.i ? " in " + q.i : ""}`;
    if ("w" in q || "m" in q) return {s: ["maybe", none ? "Not sure." : "Likely.", `Listed as ${"w" in q ? "wild " : ""}trout water` +
      (none ? `; ${none}` : "k" in q ? `, and stocked${yr(q.k)}` : "i" in q ? `; ${seen}` : brief ? `; ${brief}` : "; no survey here yet")], t: `Listed as ${"w" in q ? "wild " : ""}trout water` +
      (none ? `, but ${none}` : "k" in q ? ` and stocked${yr(q.k)}` : "i" in q ? `; trout seen here${q.i ? " in " + q.i : ""}` : less ? `; ${less}` : "; no survey here yet")};
    if ("k" in q) return {s: [none ? "maybe" : "yes", "Stocked.", (q.k ? `Last on record: ${q.k}` : "No year is given") + (none ? `; ${none}` : "i" in q ? `; ${seen}` : "")], t: `Stocked with trout${yr(q.k)}` + (none ? `; ${none}` : "i" in q ? "; trout also seen here" : "")};
    if (none) return {s: "i" in q ? ["maybe", "Not sure.", `${up(none)}; ${seen}`] : ["no", "None found", `in a ${q.x} survey`], t: `A ${q.x} survey found no trout here` + ("i" in q ? `; trout seen here${q.i ? " in " + q.i : ""}` : "")};
    if ("i" in q) return {s: ["maybe", "Seen here" + (q.i ? ` in ${q.i}.` : "."), "No survey yet"], t: `Trout seen here${q.i ? " in " + q.i : ""}; no survey yet`};
    // a species record that isn't in the trout records, else the nearest record along the same water
    const own = [...(p.sp || "").matchAll(/([A-Z])(\d{4})/g)];
    if (own.length) { const y = own.map(m => m[2]).sort().pop(); return {s: ["yes", "Recorded here.", `${Up(own.map(m => m[1]))}, ${y}; ${brief || "no survey yet"}`], t: `${up(join(own.map(m => m[1])))} recorded here in ${y}; ${less || "no survey yet"}`}; }
    const near = (p.spn || "").split(",").map(t => /^([A-Z]):\d+:([ud])(\d+)$/.exec(t)).filter(Boolean).sort((a, b) => a[3] - b[3]);
    if (near.length) { const [, , w, d] = near[0], cs = near.filter(m => m[2] === w && m[3] === d).map(m => m[1]);
      const at = `${join(cs)} found ${d} mi ${w === "u" ? "upstream" : "downstream"}`;
      return {less, near: `found ${d} mi ${w === "u" ? "upstream" : "downstream"}`, s: less ? ["unknown", "Not known.", `${up(brief)}; ${at}`] : ["unknown", "No survey here.", up(at)], t: `${less ? up(less) : "No survey here yet"}; ${join(cs)} found ${d} mi ${w === "u" ? "upstream" : "downstream"}`}; }
    return {less, s: less ? ["unknown", "Not known.", `${up(brief)}; no survey yet`] : ["unknown", "No survey here", "that we know of"], t: less ? up(less) : "No survey here yet (many creeks have none)"};
  }
  // the walk in to public water, where some of it leaves the land on record as open (creekfacts.py wi, off trails and roads; "": nothing to say)
  function walkWords(p) {
    if (!p.wi) return "";
    return `Check the walk in: off the trails and roads, about ${p.wi < 1000 ? `${p.wi} ft` : `${(p.wi / 5280).toFixed(1)} mi`} of it crosses land not recorded as open to the public. Ask first, or go another way.`;
  }
  // whose land: [the line's words, the warning by Directions ("": none)]. Where the map has the public access lists
  // (map_public.js), their word stands (v: publicCard's), never the banks' alone: private land can be open by agreement
  function landWords(p, v) {
    const la = p.la || "", ASK = "ask first, unless posted open";      // (one line on a phone)
    if (v) {
      // (Virginia lists 345 stretches of the Lexington map whose banks the land records show as private: owners who let people fish, for
      // part of the year, where the state's signs stand. The list alone read as "go anywhere")
      if (/^listed as public/.test(v)) return la === "p" ? ["Listed as open to the public, but the banks are private land.",
        "Private banks: fish only where the state's signs allow it, and read “Who can fish here”"] : ["Listed as open to the public.", ""];
      if (/^open with/.test(v)) return ["Open with limits.", "Open with limits: read “Who can fish here” first"];
      if (/closed/.test(v)) return [/^part/.test(v) ? "Part is closed." : "Closed to the public.", "Closed" + (/^part/.test(v) ? " in part" : "") + ": read “Who can fish here” first"];
      if (/^public/.test(v)) return [la === "o" ? "Public land." : "Partly public land.", la === "o" ? "" : "Partly private land: stay on the public side"];
      if (/^not sure/.test(v)) return ["Not known who may fish it.", "Not known who may fish here: check first"];
    }
    return la === "o" ? ["Public land.", ""]
      : la[0] === "h" ? [`Partly public land (about ${+la.slice(1) * 10}%).`, "Partly private land: " + ASK]
      : la === "p" ? ["Private land.", "Private land: " + ASK]
      : la === "r" ? ["Limited or closed land.", "Limited or closed land: check its rules first"]
      : ["Landowner not known.", "Landowner not known: check before you walk in"];
  }
  // Directions to where a way in starts [lat, lon], or what stands against it: nobody may go in there today (an order), or
  // the start is at a closed place, which is said over the button, and takes its place where it is the lot or trailhead itself
  function goHtml(th, label, p) {
    if (!th || window.placeSay && placeSay.noWay(p, O.D)) return "";
    const la = +th[0], lo = +th[1], x = window.placeSay ? placeSay.closedAt(la, lo, O.D) : null;
    return (x ? placeSay.startLine(x) : "") + (x && x.hard ? "" :
      `<a class="sh-go" target="_blank" rel="noopener" href="${dirUrl(la, lo)}" data-ll="${la},${lo}">${ic("car")}${label}</a>`);
  }
  // an access site, a trailhead or a parking lot (map_places.js writes the card)
  function placeCard(el, p, info) {
    const c = $(".maplibregl-popup-content", el), x = $(".maplibregl-popup-close-button", c);
    [...c.childNodes].forEach(n => { if (n !== x) n.remove(); });
    c.insertAdjacentHTML("beforeend", placeSay.card(p, info, O.D, dirUrl, ic));
    $(".sh-a-share", c).addEventListener("click", () => share({n: p.n}, info));
  }
  function card(el, p, info) {
    const c = $(".maplibregl-popup-content", el), pp = $(".pp", c), tbl = pp && $("table", pp);
    if (!tbl) return;
    pp.classList.add("sh-card");
    const name = $(":scope > b", pp), where = $(":scope > .dw", pp);
    const fsr = $("tr.fwr", tbl) || $("tr.fsr", tbl), fsb = fsr && $(".fsb", fsr);
    const rank = fsr ? (/ahead of[^ⓘ]*/.exec(fsr.cells[1].textContent) || [""])[0].trim() : "";
    const fs = Math.round(+p.fs || 0);
    // the badge: the score the fish key's toggle chose (map_filter.js), WILD by default; STOCKED where the stocked
    // score is chosen (or is the better under "Best") and the reach has one (stocked.py)
    const sk = window.streamFilter ? streamFilter.score() : "", ss = p.ss == null ? null : Math.round(+p.ss);
    const useS = ss !== null && (sk === "s" || (sk === "b" && ss > fs));
    const bv = useS ? ss : fs, kb = (window.troutKinds && (troutKinds.badge(p, sk) || troutKinds.blank(p, sk))) || [bv, useS ? "STOCKED" : "ALL TROUT"];       // (Native, Bigger: map_kinds.js)
    const hd = make("div", "sh-hd", `<div class="sh-badge" style="background:${fsCol(+kb[0] || 0)}"><b>${kb[0]}</b><span>${kb[1]}</span></div><div class="sh-hx"></div>`);
    const hx = $(".sh-hx", hd);
    if (name) { name.classList.add("sh-name"); hx.appendChild(name); }
    if (where) hx.appendChild(where);
    if (rank && !useS && kb[1] === "ALL TROUT") hx.appendChild(make("div", "sh-rank", esc(rank.replace(/^ahead/, "Ahead").replace(/reaches here$/, "creeks on this map"))));
    // The card in short (the user, 2026-12-30, "Yes, build it"): the head, a danger in the water, four answers, "How is it today?", the
    // buttons. What it said in full before stands behind the answer it belongs to, a tap away (docs/creek-card.md has every line's place)
    const R = window.creekRows, parts = [hd], behind = {trout: [], fish: [], season: [], far: []};
    // fishing closed or by permit on this stretch (06_map.py's fr): first behind "Can I fish it?", whose word it is too.
    // The notes begin with it too (for the other popups): here they keep the rest
    if (p.fr) {
      behind.fish.push(make("div", "sh-care sh-rule", esc("⚠ " + p.fr)));
      const nr = rowOf(tbl, "Notes"), nt = nr ? nr.cells[1].textContent : "";
      if (nt === "⚠ " + p.fr) nr.remove();
      else if (nt.startsWith("⚠ " + p.fr + " · ")) nr.cells[1].textContent = nt.slice(p.fr.length + 5);
    }
    // land closed to entry (closedwaters.py, map3d.html shutLine): "Closed." is the answer, and no way in, or only to the parking outside
    // (and the closed areas and rules it lies in: map_places.js)
    const shut = p.shut != null, noWay = shut || window.placeSay && placeSay.noWay(p, O.D);
    behind.fish.push(...pp.querySelectorAll(":scope > .shut:not(.way)"));
    // what can hurt somebody stays in sight, with today's high water: a dam upstream that people work, a debris-flow hazard after a fire
    const notes = rowOf(tbl, "Notes"), said = l => { const r = rowOf(tbl, l); return r ? r.cells[1].textContent.split(" · ").filter(Boolean) : []; };
    const HURT = /^⚠ (?:Dam |debris-flow)/, mine = {n: said("Notes"), b: said("Fire")};
    mine.n.concat(mine.b).filter(x => HURT.test(x)).forEach(x => parts.push(make("div", "td-quiet sh-hurt", esc(x))));
    const top = 1;
    // are trout proven, and who may fish it (a map built since creekfacts.py)
    const pubr = $("tr.pubr", tbl), known = ((((O.D || {}).tiles || {}).classes || {}).drive) && !p.__err;
    const land = known ? landWords(p, pubr ? pubr.cells[1].dataset.v : "") : null;
    const walk = known && !noWay ? walkWords(p) : "";
    const proof = known ? proofWords(p) : null;
    if (known) {
      behind.trout.push(make("div", "sh-know" + (proof.good ? " good" : ""), `<b>${esc(proof.t)}.</b>`));
      if (!shut) behind.fish.push(make("div", "sh-know", `<b>${esc(land[0])}</b>${walk ? " Check the walk in." : ""}`));
    }
    // the season: the calendar's line for this half-month, the usual and not today's ("Usual for Dec 16–31: good")
    const calr = $("tr.calr", tbl), cald = calr && $(".cald", calr);
    let band = null;
    const when = {line: "", score: 0, tod: "", high: false, away: noWay};       // (what the row "This season?" says, from the same line)
    if (cald && !noWay) {          // (nothing to fish with now where nobody may go in)
      const b = $(":scope > b", cald), first = b ? (b.textContent + (b.nextSibling && b.nextSibling.nodeType === 3 ? b.nextSibling.textContent : "")) : "";
      const sc = +((/\((\d+)\)/.exec(first) || [])[1] || 0), tod = $("i", cald);
      const now = band = make("div", "sh-now " + (sc >= 55 ? "good" : sc >= 35 ? "fair" : ""));
      Object.assign(when, {line: first, score: sc, tod: tod ? tod.textContent : ""});
      now.innerHTML = `<b>${esc(first.replace(/\s*\(\d+\)/, ""))}</b>` + (tod ? ` · ${esc(tod.textContent)}` : "");
      // what to fish with now: the hatches likely on and a few flies (map_calendar.js troutCal.fly; the user's "What
      // to fish with", 2026-12-02); the calendar's half-months give more
      const fk = window.troutCal && troutCal.fly ? troutCal.fly(p) : null;
      if (fk && fk.short) now.insertAdjacentHTML("beforeend", `<div class="sh-fly">${esc(fk.short)}</div>`);
      behind.season.push(now);
    }
    // the four answers
    const rows = make("div", "sq-rows"), q = {}, sk0 = window.streamFilter ? streamFilter.score() : "";
    const wild = window.troutKinds && p.tk ? troutKinds : null, permits = !noWay && window.placeSay && placeSay.permitsOf ? placeSay.permitsOf(p, O.D) : [];
    const day = l => (window.placeSay && placeSay[l] ? placeSay[l](p, O.D) : []).map(x => ({t: x.r.t, k: x.r.k, now: x.now}));
    const far = start => R.far({acc: p.acc, shut, away: noWay, ways: day("ways"), start, walk: !!walk});
    const add = (k, a) => rows.appendChild(q[k] = R.row(k, a));
    add("trout", proof ? R.trout(proof, wild ? wild.answer(p, sk0) : null, wild ? wild.likely(p) : "") : ["unknown", "Not known", "on this map yet"]);
    add("fish", R.fish({shut: shut ? (((O.D.lbl || {}).shut || [])[+p.shut] || {}).t || "Closed to the public" : "", orders: day("orders"), fr: p.fr, line: land ? land[0] : "", permits, name: p.n, flags: p.flags}));
    add("season", R.season(when));
    add("far", far(false));
    parts.push(rows);
    // how it is today, from the live gauges and the weather (map_today.js): its numbers while "Today" is on, before the
    // answers, else one button that gets them for this creek; what is known of high or big water stands at the head
    if (!noWay && window.troutToday && troutToday.ready() && info.fid != null) {
      const box = troutToday.card(p, info.fid, useS, band);
      box.addEventListener("water-high", e => { when.high = e.detail; R.set(q.season, R.season(when)); });      // (no green beside a warning of high water)
      parts.splice(troutToday.on() ? top : parts.length, 0, box);
      parts.splice(top, 0, box.top);
    }
    const accRow = rowOf(tbl, "Access"), t = accRow ? trip(accRow.cells[1].textContent) : "";
    if (t && (!noWay || shut)) behind.far.push(make("div", "sh-trip", t));
    // under the times: the roads on the way that are closed to cars, a gate, and what the way in depends on today (map_places.js)
    if (!noWay && window.placeSay) behind.far.push(...make("div", "", placeSay.wayRoads(p.acc)).children);
    behind.far.push(...pp.querySelectorAll(":scope > .shut.way"));
    const warn = ["Heat", "Fire", "Notes"].map(l => rowOf(tbl, l)).filter(Boolean);
    // of the water's quality (chemistry.py card()) what is wrong with it; the reading alone is no warning: it's in "Water"
    const bad = (p.wq || "").split(" · ").filter(x => /too acid for trout|impaired list|as one group/.test(x));
    // each where it is asked: the heat by the season, the fire and the water by the trout, whose land and what kind by "Can I fish it?"
    const tell = (k, xs) => { if (xs.length) behind[k].push(make("div", "sh-warn", xs.map(x => `<div>${esc(x)}</div>`).join(""))); };
    const channel = x => /fish score ×/.test(x), quiet = xs => xs.filter(x => !HURT.test(x));
    tell("season", said("Heat").length ? [rowOf(tbl, "Heat").cells[1].textContent] : []);
    tell("trout", [quiet(mine.b).join(" · "), ...bad, ...quiet(mine.n).filter(channel)].filter(Boolean));
    if (land && land[1] && !noWay) behind.fish.push(make("div", "sh-care", esc(land[1])));
    tell("fish", quiet(mine.n).filter(x => !channel(x)));
    if (walk) behind.far.push(make("div", "sh-care", esc(walk)));
    // the permit or pass its banks' land asks for (map_places.js; the user, 2026-12-30), before the button too
    if (!noWay && window.placeSay && placeSay.permits) behind.fish.push(...make("div", "", placeSay.permits(p, O.D)).children);
    // the one thing this map doesn't hold yet, said where it is looked for
    if (!noWay) behind.fish.push(make("div", "sq-note", "Fishing seasons and catch limits aren't on this map: look them up with the state before you go."));
    // p.th: the parking outside closed land, or where to stop for a creek right by its road (06_map.py), which has no route
    const go = make("div", "sh-way"), th0 = typeof p.th === "string" ? JSON.parse(p.th) : p.th;
    if (th0) go.innerHTML = goHtml(th0, shut ? "Directions to the parking outside it" : "Directions to the creek", shut ? {} : p);
    // the start of the way in closed today: the row "How far?" says so
    const started = th => { if (th && !noWay && window.placeSay && placeSay.closedAt(+th[0], +th[1], O.D)) R.set(q.far, far(true)); };
    started(th0);
    const prof = $(":scope > a[href^='profiles.html']", pp);
    const acts = make("div", "sh-acts",
      `<button type="button" class="sh-act sh-a-route" hidden>${ic("route")}Route</button>` +
      `<button type="button" class="sh-act sh-a-share">${ic("share")}Share</button>` +
      (prof ? `<a class="sh-act" href="${esc(prof.getAttribute("href"))}" target="_blank">${ic("prof")}Profile</a>` : "") +
      ($(".lkb", tbl) ? `<button type="button" class="sh-act sh-a-like">${ic("like")}Similar</button>` : ""));
    parts.push(acts, go);          // Directions right under the round buttons
    // whether the flow, the water temperature and the fish were measured on this creek or estimated (measuredwords.py): the
    // reach's own words, else what most reaches say
    const how = k => esc(p[k] ?? (((O.D || {}).lbl || {}).known || {})[k] ?? "");
    // the popup's own rows, in folded sections
    const sec = (title, v, rows, open) => {
      rows = rows.filter(Boolean);
      if (!rows.length) return null;
      const d = make("details", "sh-sec", `<summary>${title}<span class="v">${v || ""}</span></summary><div><table></table></div>`);
      if (open) d.open = true;
      rows.forEach(r => $("table", d).appendChild(r));
      return d;
    };
    const why = fsb ? make("details", "sh-sec", `<summary>Why it scores ${fs} for all trout<span class="v">${esc(rank.replace(/^ahead of /, "").replace(/ of reaches here/, " here"))}</span></summary><div></div>`) : null;
    if (why) $("div", why).appendChild(fsb);
    // the stocked-trout score (map_score.js ssRow): its breakdown, the agency's words and the delayed-harvest rule
    const ssr = $("tr.ssr", tbl), ssb = ssr && $(".fsb", ssr);
    const stock = (ssr || rowOf(tbl, "Stocking")) ? make("details", "sh-sec",
      `<summary>${ss !== null ? `Stocked water: ${ss}` : "Stocked water"}<span class="v">${p.dh ? "delayed harvest" : ""}</span></summary><div><table></table></div>`) : null;
    if (stock) {
      if (ssb) $("div", stock).prepend(ssb);
      [rowOf(tbl, "Next stocking"), rowOf(tbl, "Notice"), rowOf(tbl, "Stocking"), rowOf(tbl, "Delayed harvest")].filter(Boolean).forEach(r => $("table", stock).appendChild(r));
      if (useS) stock.open = false;
    }
    const best = calr ? (($(".calh", calr) || {}).textContent || "").replace(/^Best time\s*/, "") : "";
    const route = $("tr.rtr", tbl);
    // who can fish here (map_public.js): in the state's words, and which banks are public land
    const pubs = pubr ? make("details", "sh-sec", `<summary>Who can fish here<span class="v">${esc(pubr.cells[1].dataset.v)}</span></summary><div></div>`) : null;
    if (pubs) { $("div", pubs).append(...pubr.cells[1].childNodes); pubr.remove(); }
    // (on land closed to entry the head says it: a list or a map of public banks that has the stretch as open says less)
    const secs = [shut && pubr && !/closed/.test(pubr.cells[1].dataset.v) ? null : pubs, ...(useS ? [stock, why] : [why, stock]),
      sec("Best time", esc(best), [calr]),
      sec("Getting there", "", [accRow, route]),
      sec("Water", how("hw"), [$("tr.spr", tbl), rowOf(tbl, "Summer flow") || rowOf(tbl, "NHD flow"), rowOf(tbl, "Water quality"), rowOf(tbl, "Oxygen"), rowOf(tbl, "Sun"),
                     rowOf(tbl, "Bedrock"), rowOf(tbl, "Drains"), rowOf(tbl, "Soil")]),     // 11f_bedrock.py: the rock, and its limestone share
      sec("Trout", how("hf"), [rowOf(tbl, "Trout"), rowOf(tbl, "Species"), rowOf(tbl, "Water class"), rowOf(tbl, "Spawning"),
                     rowOf(tbl, "Fish barrier downstream")])];      // 11g_barriers.py: the agencies' inventories
    if (fsr) fsr.remove();
    if (ssr) ssr.remove();
    warn.forEach(r => r.remove());
    const rest = [...tbl.rows];
    secs.push(sec("More details", "", rest));
    tbl.remove();
    pp.prepend(...parts);
    secs.filter(Boolean).forEach(s => pp.insertBefore(s, prof || null));
    Object.keys(behind).forEach(k => $(".sq-b", q[k]).append(...behind[k]));
    if (window.troutKinds) troutKinds.card(pp, p);
    // from each answer to the folded section with the rest of it
    [["trout", "What you are likely to find"], ["fish", "Who can fish here"], ["season", "Best time"], ["far", "Getting there"]].forEach(([k, title]) => {
      const s = $$(":scope > details.sh-sec", pp).find(d => $("summary", d).firstChild.textContent.trim() === title), b = $(".sq-b", q[k]);
      if (s) { const a = make("button", "sq-go", `${title} ›`); a.type = "button"; a.onclick = () => { s.open = true; s.scrollIntoView({block: "start", behavior: "smooth"}); }; b.appendChild(a); }
      if (!b.children.length) b.textContent = "Nothing more is known of this here.";
      // (what a tap opened comes into sight whole)
      q[k].addEventListener("toggle", () => { if (q[k].open) q[k].scrollIntoView({block: "nearest", behavior: "smooth"}); });
    });
    if (prof) prof.remove();
    const noProf = $(":scope > span.dm:last-child", pp);      // "No creek profile here": the actions say it by its absence
    if (noProf) noProf.remove();
    // Route and Directions once the route is in (map_routes.js: "route-ready")
    const onRoute = e => {
      if (!el.isConnected) { document.removeEventListener("route-ready", onRoute); return; }
      if (e.detail.el !== el) return;
      const r = e.detail.r, last = r && r.runs.length ? r.runs[r.runs.length - 1].ll : null, th = last && last[last.length - 1];
      if (th) { go.innerHTML = goHtml(th, "Directions to the trailhead", p); started(th); }
      // a creek right by the road has no way in to walk, so no trailhead: the directions go to the creek itself, on a map
      // whose reaches don't say where to stop (p.th)
      else if (r && !th0 && !noWay) go.innerHTML = goHtml(p.x != null && p.y != null ? [p.y, p.x] : [info.lngLat.lat, info.lngLat.lng], "Directions to the creek", p);
      const see = $(".rts", el), rb = $(".sh-a-route", el);
      if (see) { rb.hidden = false; rb.onclick = () => see.click(); }
    };
    document.addEventListener("route-ready", onRoute);
    $(".sh-a-share", el).addEventListener("click", () => share(p, info));
    const like = $(".sh-a-like", el);
    if (like) like.addEventListener("click", () => { const b = $(".lkb", el); if (b) b.click(); });
  }
  function share(p, info) {
    const ll = info.lngLat, z = Math.max(14, Math.round(M.getZoom()) + 1), name = p.n || p.name || "";
    const url = `${location.origin}${location.pathname}#${ll.lat.toFixed(5)},${ll.lng.toFixed(5)},${z}` + (name ? `,pin,${encodeURIComponent(name)}` : "");
    if (navigator.share) navigator.share({title: name || document.title, url}).catch(() => {});
    else if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => toast("Link copied"), () => toast(url));
    else toast(url);
  }

  // ---- waterfalls and swimming holes (the user, 2026-12-01: option 3 of falls-swim) ----
  // A fall's card: its height (as its source gives it, or the terrain's drop, said so), the creek it's on and its size
  // and summer flow, the rule there if there is one (placerules.py: private land, no swimming, closed), first of all and
  // in place of any word of swimming, why it's marked for swimming (known, likely, possible), drive and walk-in times, Directions to the
  // trailhead of its creek's approach (only that point's coordinates), Share, its creek's profile, its source page.
  const FT = 3.28084, SQ = 0.386102;
  const FALL_COL = {fall: "#1971c2", cascade: "#4dabf7", swim: "#0c8599", likely: "#15aabf", possible: "#0c8599", uncheck: "#1971c2"};
  const hText = (hm, hs) => hm == null ? "" : hs === "l" ? `${Math.round(hm * FT)} ft` : `≈${Math.round(hm * FT)} ft drop`;
  function fallCard(el, p, info, pop) {
    const c = $(".maplibregl-popup-content", el), x = $(".maplibregl-popup-close-button", c);
    const old = document.createElement("div");
    old.innerHTML = p.html || "";
    const prof = $("a[href^='profiles.html']", old), srcA = [...old.querySelectorAll("a")].find(a => /Source page/.test(a.textContent));
    const un = info.id === "unmapped", ic0 = p.ic || (un ? "uncheck" : "fall"), hm = p.hm == null ? null : +p.hm;
    // an unmapped find's pool (06_map.py pl: the drop's foot on the drawn creek): drawn only while its card is open
    let pl = p.pl;
    if (typeof pl === "string") { try { pl = JSON.parse(pl); } catch (e) { pl = null; } }
    const poolFt = un && Array.isArray(pl) && p.pm != null ? Math.max(5, Math.round(+p.pm * FT / 5) * 5) : null;
    if (un && Array.isArray(pl) && ic0 === "possible" && pop) {
      const ring = document.createElement("div");
      ring.className = "pool-ring"; ring.title = "Where the pool would be: the drop's foot";
      const mk = new maplibregl.Marker({element: ring}).setLngLat(pl).addTo(M);
      pop.on("close", () => mk.remove());
    }
    // the note without what the card says elsewhere: its rule (06_map.py begins the note with it) and its other names
    const rule = window.fallRule ? fallRule(p) : null, aka = (/(?:^| )Also called (.+?)\.(?= [A-Z][a-z]+:|$)/.exec(p.note || "") || [])[1];
    let note = String(p.note || "");
    if (rule && note.startsWith(rule.t)) note = note.slice(rule.t.length).trim();
    if (aka) note = note.replace(/(?:^| )Also called .+?\.(?= [A-Z][a-z]+:|$)/, "").trim();
    const kind = String(p.kind || "waterfall").replace(/^./, m => m.toUpperCase());
    const name = String(p.name || kind).replace(/^./, m => m.toUpperCase());
    const a = p.akm != null ? +p.akm * SQ : null, aTxt = a == null ? "" : a >= 100 ? Math.round(a) : a >= 1 ? a.toFixed(1) : a.toFixed(2);
    // a pool worked out from height and flow is no swimming place: said so, and that nobody has checked it (the user's
    // cards sent people to swim where they mustn't, 2026-12-29)
    const drop = hm == null ? "" : p.hs === "l" ? `the ${Math.round(hm * FT)}-ft height` : `a drop of about ${Math.round(hm * FT)} ft`;
    const unsure = "Nobody has checked its depth, its safety or whether you may go there.";
    const swim = ic0 === "swim" ? `<b>Known swimming hole</b> · ${esc(p.src || "")}`
      : ic0 === "likely" ? `<b>May have a pool</b>: worked out from ${drop} and a creek of ${aTxt} sq mi that flows all summer. ${unsure}`
      : ic0 === "possible" ? `<b>May have a pool</b>: worked out from ${drop} and a creek of ${aTxt} sq mi that flows all summer` +
        (poolFt != null ? `; it would be about ${poolFt} ft below the drop's top, at its foot (the ring on the map)` : "") + `. ${unsure}` : "";
    // how an unmapped find was found, and that nobody has checked it
    // since 05f_falls.py (2026-12-02): how sure the finder is (cf) and why (wy), in plain words
    const cf = p.cf == null ? null : +p.cf, cfTxt = {3: "High confidence", 2: "Medium confidence", 1: "Low confidence"}[cf];
    const found = !un ? "" : p.wy ? `<div class="sh-now fall-found"><b>${cfTxt || "Found in the elevation data"}</b>: ${esc(String(p.wy))} No map or waterfall guide lists it, and nobody has checked it.</div>`
      : `<div class="sh-now fall-found"><b>Found in the elevation data</b>: the creek drops about ${Math.round(hm * FT)} ft${p.run != null ? ` over ${Math.round(+p.run * FT)} ft` : ""} here, a step no map or waterfall guide lists. Nobody has checked it: it may be a fall, a cascade or a steep run.</div>`;
    const legs = [p.dr != null ? `<span>${ic("car")}${mins(+p.dr)} drive</span>` : "", p.ap != null ? `<span>${ic("boot")}${+p.ap > 0 ? mins(+p.ap) + " walk in" : "at the road"}</span>` : ""].join("");
    const badge = hm != null ? `<b>${Math.round(hm * FT)}</b><span>${p.hs === "l" ? "FEET" : "FT DROP"}</span>` : `<b>≋</b><span>${/swim/.test(ic0) ? "SWIM" : "FALLS"}</span>`;
    const html = `<div class="pp sh-card fall-card"><div class="sh-hd"><div class="sh-badge${un ? " un" : ""}" style="${un ? "color" : "background"}:${FALL_COL[ic0] || FALL_COL.fall}">${badge}</div>
      <div class="sh-hx"><b class="sh-name">${esc(name)}</b><div class="dw">${name === kind ? (p.cr ? "On " + esc(p.cr) : "") : esc(kind) + (p.cr ? " on " + esc(p.cr) : "")}</div>${aka ? `<div class="dw">Also called ${esc(aka)}</div>` : ""}
      <div class="sh-rank">${[a != null ? `Creek drains ${aTxt} sq mi` : "", p.wc ? esc(p.wc) : "", hm == null ? "" : p.hs === "l" ? "height as listed" : p.hs === "d" ? "steepest step only (lidar), the whole fall may be higher" : "drop from elevation data, not the fall's own height"].filter(Boolean).join(" · ")}</div></div></div>
      ${window.shutLine ? shutLine(p) : ""}${p.nb ? `<div class="sh-now fall-nb">${esc(p.nb)}</div>` : ""}${found}${swim ? `<div class="sh-now fall-swim ${ic0}">${swim}</div>` : ""}${legs ? `<div class="sh-trip">${legs}</div>` : ""}
      ${legs && window.placeSay ? placeSay.wayRoads(p.wr) : ""}${window.wayLines ? wayLines(p) : ""}${goHtml(p.th, "Directions to the trailhead", p)}
      <div class="sh-acts"><button type="button" class="sh-act sh-a-share">${ic("share")}Share</button>
      ${prof ? `<a class="sh-act" href="${esc(prof.getAttribute("href"))}" target="_blank">${ic("prof")}Profile</a>` : ""}
      ${srcA ? `<a class="sh-act" href="${esc(srcA.getAttribute("href"))}" target="_blank" rel="noopener">${ic("info")}Source</a>` : ""}</div>
      ${note ? `<div class="fall-note">${esc(note)}</div>` : ""}<div class="dm fall-src">${un ? "Source: USGS 3DEP elevation data (this map's own search for steps)" : "Source: " + esc(p.src || "")}</div></div>`;
    [...c.childNodes].forEach(n => { if (n !== x) n.remove(); });
    c.insertAdjacentHTML("beforeend", html);
    $(".sh-a-share", c).addEventListener("click", () => share({n: name}, info));
  }

  // A drop found in the terrain (the drop layers, map3d.html; the user, 2026-12-02: "bring back all of the different
  // options but make the UI better"): its card says what the drop's status means in plain words (06_map.py drop_what),
  // how much the creek drops there, where its pool is (the teal mark at its foot, joined by the line in its colour), how
  // far its mark moved onto the drawn creek, and the listed fall or unmapped find it is; the terrain's numbers fold
  // under "From the terrain data".
  function dropCard(el, p, info) {
    const c = $(".maplibregl-popup-content", el), x = $(".maplibregl-popup-close-button", c);
    const old = document.createElement("div");
    old.innerHTML = p.html || "";
    const prof = $("a[href^='profiles.html']", old), sat = [...old.querySelectorAll("a")].find(a => /Satellite/.test(a.textContent));
    const W = ((O.D || {}).drop_what || {})[p.s] || {}, col = ((O.D || {}).drop_colors || {})[p.s] || "#495057";
    const cap = s => String(s || "").replace(/^./, m => m.toUpperCase());
    const hm = p.h == null ? null : +p.h, hf = hm == null ? null : Math.round(hm * FT);
    const name = p.kf ? String(p.kf) : cap(p.s || "Drop");
    const a = p.akm != null ? +p.akm * SQ : null, aTxt = a == null ? "" : a >= 100 ? Math.round(a) : a >= 1 ? a.toFixed(1) : a.toFixed(2);
    const r5 = m => Math.max(5, Math.round(+m * FT / 5) * 5);
    const icon = window.dropIcon ? `<img src="${dropIcon(p.s, col).toDataURL()}" alt="" style="width:20px;height:20px">` : "";
    const what = `<div class="sh-now fall-found"><b>${esc(cap(p.s))}</b>: ${esc(W.t || "a step the elevation data shows.")}` +
      (p.kf ? ` This one is <b>${esc(String(p.kf))}</b>.` : "") + (p.why ? ` Here: ${esc(String(p.why))}.` : "") + `</div>`;
    const lines = [
      hf != null ? `The creek drops about <b>${hf} ft</b>${p.run != null ? ` over ${Math.round(+p.run * FT)} ft` : ""} here (${p.tw === "u" ? "the finder's height: the steepest stretch of its step" : "the elevation data's step from its top to its foot, not a fall's own height"}).` : "",
      p.pm != null ? `<b>Its pool or base</b>: the teal ${window.poolIcon ? `<img src="${poolIcon(col).toDataURL()}" alt="" style="width:14px;height:14px;vertical-align:-2px">` : ""} mark about ${r5(p.pm)} ft downstream, at the drop's foot, joined to it by the line in its colour.` : "",
      p.tw === "f" ? `With <b>Waterfalls &amp; swimming holes</b> on, the drop is that fall's icon (one mark, not two); its pool stays.` :
      p.tw === "u" ? `The finder also shows it as an unmapped find${{3: " (high confidence)", 2: " (medium confidence)", 1: " (low confidence)"}[+p.ucf] || ""}: with <b>Waterfalls &amp; swimming holes</b> on, that find's icon and card stand for this drop and its pool, and these marks hide.` : "",
      p.sn != null && +p.sn >= 5 ? `Its mark is moved ${r5(p.sn)} ft onto the creek as the map draws it (the elevation data's channel runs beside the mapped line).` : ""
    ].filter(Boolean).map(s => `<li>${s}</li>`).join("");
    const html = `<div class="pp sh-card fall-card drop-card"><div class="sh-hd"><div class="sh-badge" style="background:${col}">${hf != null ? `<b>${hf}</b><span>FT DROP</span>` : "<b>≋</b><span>DROP</span>"}</div>
      <div class="sh-hx"><b class="sh-name">${icon} ${esc(name)}</b><div class="dw">${p.kf ? esc(cap(p.s)) + (p.cr ? " on " + esc(p.cr) : "") : p.cr ? "On " + esc(p.cr) : "On an unnamed creek"}</div>
      <div class="sh-rank">${[a != null ? `Creek drains ${aTxt} sq mi` : "", p.wc ? esc(p.wc) : "", "found in the elevation data"].filter(Boolean).join(" · ")}</div></div></div>
      ${window.shutLine ? shutLine(p) : ""}${what}${lines ? `<ul class="drop-pts">${lines}</ul>` : ""}
      <div class="sh-acts"><button type="button" class="sh-act sh-a-share">${ic("share")}Share</button>
      ${prof ? `<a class="sh-act" href="${esc(prof.getAttribute("href"))}" target="_blank">${ic("prof")}Profile</a>` : ""}
      ${sat ? `<a class="sh-act" href="${esc(sat.getAttribute("href"))}" target="_blank" rel="noopener">${ic("info")}Satellite</a>` : ""}</div>
      ${p.html ? `<details class="drop-more"><summary>From the terrain data</summary><div class="dm">${p.html}</div></details>` : ""}
      <div class="dm fall-src">Source: USGS 3DEP elevation data (this map's own search for steps)</div></div>`;
    [...c.childNodes].forEach(n => { if (n !== x) n.remove(); });
    c.insertAdjacentHTML("beforeend", html);
    $(".sh-a-share", c).addEventListener("click", () => share({n: name}, info));
  }

  // The list in the sheet while the falls are on: Nearest (to your location once the map has it, else the map's middle),
  // Tallest and Swimming (both in view); a tap flies there and opens its card. From fs_list (06_map.py, map3d_core.js):
  // [lon, lat, name, icon, height m, height source, creek, drainage km², rank, confidence (finds: 3 high .. 1 low), on land closed to entry (its place in lbl.shut), its rule (its place in lbl.fall_rules)], known
  // falls ("f") and the unmapped finds ("u"); the tabs: Nearest, Tallest, Swimming (known, likely, possible, then by creek
  // size), Unmapped (the surest first, then the tallest).
  // Under the tabs, where the rows carry them ([10] the drive in minutes, [11] whose land the spot is: creekfacts.py), two
  // filters: the longest drive, and public land only (the spot and what is round it). The map's icons follow them. They
  // aren't kept for the next visit, so a fall isn't missed for a filter you forgot.
  // the sheet open or folded (a phone) and the falls list's tab, as you left them (map3d.html keeps the rest)
  const SH_KEY = "streams.shell.v1";
  const shKept = () => { try { return JSON.parse(localStorage.getItem(SH_KEY) || "{}") || {}; } catch (e) { return {}; } };
  const shKeep = c => { try { localStorage.setItem(SH_KEY, JSON.stringify(Object.assign(shKept(), c))); } catch (e) { /* private browsing */ } };
  let flist = null, fsort = ["near", "tall", "swim", "un"].includes(shKept().fsort) ? shKept().fsort : "near";
  const fallsOn = () => { const c = sw("falls"); return !!(c && c.checked); };
  const fItems = () => { const L = (O.D && O.D.fs_list) || {f: [], u: []};
    // (the drive and the land of a map made before 2026-12-30 stand where "closed" and its rule are now: creekfacts.py)
    if ((((O.D || {}).tiles || {}).classes || {}).drive) [L.f, L.u || []].forEach(l => l.forEach(r => { if (r.length === 12) r.splice(10, 0, null, null); }));
    return L.f.map((r, i) => ({r, i, layer: "falls"})).concat((L.u || []).map((r, i) => ({r, i, layer: "unmapped"}))); };
  function fallsFrame() {
    if (M.getZoom() >= 8.5) return;
    const xs = fItems().map(o => o.r[0]), ys = fItems().map(o => o.r[1]);
    if (!xs.length) return;
    M.fitBounds([[Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)]],
      {padding: {top: 80, bottom: (parseFloat(getComputedStyle(document.body).getPropertyValue("--sheet")) || 0) + 20, left: 20, right: narrow() ? 64 : 20}, maxZoom: 10, duration: 800});
  }
  function fallsList() {
    if (!fItems().length || !home) return;
    const icons = {};
    if (window.fallIcon) ["fall", "cascade", "swim", "likely", "possible", "uncheck"].forEach(k => { const cv = document.createElement("canvas");
      cv.width = cv.height = 44; cv.getContext("2d").putImageData(fallIcon(k), 0, 0); icons[k] = cv.toDataURL(); });
    flist = make("section", "fl-box", `<div class="fl-hd"><b>Waterfalls &amp; swimming holes</b><span class="fl-n"></span></div>
      <div class="fl-tabs">${[["near", "Nearest"], ["tall", "Tallest"], ["swim", "Swimming"], ["un", "Unmapped"]].map(([k, t]) => `<span data-s="${k}"${k === fsort ? ' class="on"' : ""}>${t}</span>`).join("")}</div>` +
      (fItems().some(o => o.r[12] != null) ? `<div class="fl-f"><select aria-label="The longest drive"><option value="0">Any drive</option>` +
        [30, 45, 60, 90, 120, 150, 180].filter(m => fItems().some(o => o.r[12] > m)).map(m => `<option value="${m}">Up to ${mins(m)}</option>`).join("") +
        `</select><button type="button" class="sh-chip" aria-pressed="false">${ic("tree")}Public land only</button></div>` : "") + `<div class="fl-rows"></div>`);
    $(".sh-chips", home).after(flist);
    let here = null;
    M.on("moveend", () => { if (fallsOn()) render(); });
    const ctl = (M._controls || []).find(c => c instanceof maplibregl.GeolocateControl);
    if (ctl) ctl.on("geolocate", e => { here = {lng: e.coords.longitude, lat: e.coords.latitude}; render(); });
    const miles = (o, c) => { const r = Math.PI / 180, a = Math.sin((o.r[1] - c.lat) * r / 2) ** 2 + Math.cos(c.lat * r) * Math.cos(o.r[1] * r) * Math.sin((o.r[0] - c.lng) * r / 2) ** 2;
      return 2 * 3958.8 * Math.asin(Math.sqrt(a)); };
    // the two filters, on the list and on the map's icons (their zoom rule, map3d.html fallFilter, stays)
    const ff = {drive: 0, pub: false}, lets = o => (!ff.drive || (o.r[12] != null && o.r[12] <= ff.drive)) && (!ff.pub || (o.r[13] === "o" && o.r[10] == null));
    const fbar = $(".fl-f", flist), rule = {};
    if (fbar) {
      const put = () => {
        ["falls", "unmapped"].filter(l => M.getLayer(l)).forEach(l => {
          if (!(l in rule)) rule[l] = M.getFilter(l) || ["all"];
          M.setFilter(l, ff.drive || ff.pub ? ["all", rule[l], ["in", ["id"], ["literal", fItems().filter(o => o.layer === l && lets(o)).map(o => o.i)]]] : rule[l]);
        });
        render();
      };
      const pub = $(".sh-chip", fbar), pick = $("select", fbar);
      pick.addEventListener("change", () => { ff.drive = +pick.value; pick.classList.toggle("on", !!ff.drive); put(); });
      pub.addEventListener("click", () => { ff.pub = !ff.pub; pub.classList.toggle("on", ff.pub); pub.setAttribute("aria-pressed", ff.pub); put(); });
    }
    const LAND = {o: "public land", h: "edge of public land", p: "private land", r: "limited or closed land"};
    // Tallest: heights a source gives first, then the terrain's drops (a drop over a step's whole run, larger than a fall)
    const tallKey = o => (o.r[5] === "l" ? 10000 : 0) + (o.r[4] || 0);
    const ruleOf = o => window.fallRule ? fallRule({shut: o.r[10], ru: o.r[11]}) || (o.r[10] == null ? null : {t: "Closed to the public"}) : null;
    const swimKey = o => ({swim: 3000, likely: 2000, possible: 1000}[o.r[3]] || 0) + (o.r[7] || 0) * SQ;
    function render() {
      if (!flist || flist.hidden) return;
      const ct = M.getContainer().getBoundingClientRect(), sh = parseFloat(getComputedStyle(document.body).getPropertyValue("--sheet")) || 0;
      const y0 = narrow() ? Math.min(ct.height - 1, ($("#shell-top") || ct).getBoundingClientRect().bottom - ct.top) : 0;
      const y1 = Math.max(y0 + 1, ct.height - sh), b = new maplibregl.LngLatBounds(M.unproject([0, y1]), M.unproject([ct.width, y0]));
      const c = here || M.unproject([ct.width / 2, (y0 + y1) / 2]);
      let xs = fItems().filter(o => lets(o) && (fsort === "near" || b.contains([o.r[0], o.r[1]])));
      if (fsort === "swim") xs = xs.filter(o => /swim|likely|possible/.test(o.r[3]));
      if (fsort === "un") xs = xs.filter(o => o.layer === "unmapped");
      xs.forEach(o => { o.d = miles(o, c); });
      xs.sort(fsort === "near" ? (p, q) => p.d - q.d : fsort === "tall" ? (p, q) => tallKey(q) - tallKey(p) : fsort === "un" ? (p, q) => ((q.r[9] || 0) - (p.r[9] || 0)) || ((q.r[4] || 0) - (p.r[4] || 0))
        : (p, q) => swimKey(q) - swimKey(p));
      $(".fl-n", flist).textContent = fsort === "near" ? (here ? "from you" : "from the map's middle") : `${xs.length} in view`;
      $(".fl-rows", flist).innerHTML = (fsort === "swim" && xs.length ? `<div class="dm fl-say">Only a “swimming hole” is one by its source. The other pools are worked out from height and flow: nobody has checked their depth, their safety or whether you may go there.</div>` : "") + xs.slice(0, 40).map(o => `<div class="fl-r" data-l="${o.layer}" data-i="${o.i}">${icons[o.r[3]] ? `<img src="${icons[o.r[3]]}" alt="">` : ""}
        <div><b>${esc(o.r[2])}</b>${ruleOf(o) ? `<small class="warn">${esc(ruleOf(o).t.split(/[:.]/)[0])}</small>` : ""}<small>${[hText(o.r[4], o.r[5]), {swim: "swimming hole", likely: "may have a pool, unchecked", possible: "may have a pool, unchecked", uncheck: "unmapped"}[o.r[3]] || "", {3: "high confidence", 2: "medium confidence", 1: "low confidence"}[o.r[9]] || "", o.r[6] || "", fbar && !ruleOf(o) ? LAND[(o.r[13] || "")[0]] || "landowner not known" : ""].filter(Boolean).map(esc).join(" · ")}</small></div>
        <span class="fl-d">${o.d < 10 ? o.d.toFixed(1) : Math.round(o.d)} mi${o.r[12] != null ? `<small>${ic("car")}${mins(o.r[12])}</small>` : ""}</span></div>`).join("") || `<div class="dm fl-none">None ${ff.drive || ff.pub ? "that pass the filters" : ""}${fsort === "near" ? "" : " in view"}: ${ff.drive || ff.pub ? "take one off, or " : ""}zoom out or move the map.</div>`;
    }
    $(".fl-tabs", flist).addEventListener("click", e => { const t = e.target.closest("[data-s]"); if (!t) return;
      fsort = t.dataset.s; shKeep({fsort}); $$(".fl-tabs span", flist).forEach(x => x.classList.toggle("on", x === t)); render(); });
    $(".fl-rows", flist).addEventListener("click", e => {
      const row = e.target.closest(".fl-r"); if (!row) return;
      const layer = row.dataset.l, i = +row.dataset.i, o = fItems().find(q => q.layer === layer && q.i === i);
      M.easeTo({center: [o.r[0], o.r[1]], zoom: Math.max(M.getZoom(), 13.5), duration: 700});
      // its own record: drawn on the screen, else in the tiles loaded (its card then reads the rest, as a tap's does)
      M.once("idle", () => {
        const sl = layer === "unmapped" ? "unmapped" : "falls", ll = new maplibregl.LngLat(o.r[0], o.r[1]);
        let f = M.queryRenderedFeatures({layers: [layer]}).find(q => q.id === i);
        if (!f && M.getSource("vt")) f = M.querySourceFeatures("vt", {sourceLayer: sl}).find(q => q.id === i);
        O.open(ll, M.project(ll), layer, f ? f.properties : {name: o.r[2], kind: layer === "unmapped" && o.r[3] === "possible" ? "Unmapped fall" : o.r[2],
               ic: o.r[3], hm: o.r[4], hs: o.r[5], cr: o.r[6], akm: o.r[7], shut: o.r[10], ru: o.r[11]}, f ? f.id : i);
      });
    });
    const sync = () => { flist.hidden = !fallsOn(); home.classList.toggle("fl-on", !flist.hidden); render(); setSheet(); };
    $("#layers").addEventListener("change", () => setTimeout(sync));
    sync();
  }

  // ---- a popup as the sheet ----
  function dragSheet(pop, el) {
    const c = $(".maplibregl-popup-content", el), grab = make("div", "sh-grab");
    grab.setAttribute("role", "button"); grab.setAttribute("aria-label", "More");
    const x = $(".maplibregl-popup-close-button", c);
    c.insertBefore(grab, x ? x.nextSibling : c.firstChild);
    const H = () => window.innerHeight, set = h => el.style.setProperty("--pop-h", Math.round(h) + "px");
    // half the screen, or less for a short popup (a waterfall's, a gauge's); a stream's card grows past it
    // (a creek's: its four answers and the round buttons under them without a scroll, on a phone tall enough: at most 3/4 of the screen)
    const acts = $(".sq-rows", c) && $(".sh-acts", c), need = () => acts ? Math.min(H() * 0.75, acts.getBoundingClientRect().bottom - c.getBoundingClientRect().top + c.scrollTop + 10) : 0;
    const half = () => Math.min(Math.max(H() * 0.56, need()), natural + 4), full = () => H() - 10;
    el.style.setProperty("--pop-h", "auto");
    const natural = c.getBoundingClientRect().height;
    set(half());
    let y0 = null, h0 = 0, own = !!acts;
    // what comes in after it opened (the warning by today's gauges) makes it taller, until a finger has set its height or opened an answer
    if (own) {
      const fits = () => { if (!pop.isOpen()) document.removeEventListener("popup-grow", fits); else if (own && !$(".sq[open],.td-h", c)) set(half()); };
      document.addEventListener("popup-grow", fits);
      requestAnimationFrame(() => requestAnimationFrame(fits));
    }
    grab.addEventListener("click", () => { own = false; set(c.getBoundingClientRect().height < H() * 0.8 ? full() : half()); });
    grab.addEventListener("pointerdown", e => { y0 = e.clientY; h0 = c.getBoundingClientRect().height; el.classList.add("dragging"); grab.setPointerCapture(e.pointerId); });
    grab.addEventListener("pointermove", e => { if (y0 != null) own = false, set(Math.max(80, h0 - (e.clientY - y0))); });
    const up = e => {
      if (y0 == null) return;
      const h = h0 - (e.clientY - y0); y0 = null; el.classList.remove("dragging");
      if (Math.abs(h - h0) < 8) return;
      if (h < H() * 0.25) pop.remove(); else set(h > Math.max(H() * 0.72, half() + 20) ? full() : half());
    };
    grab.addEventListener("pointerup", up); grab.addEventListener("pointercancel", up);
  }
  function popup(pop, info) {
    const el = pop.getElement();
    el.classList.add("sh-pop");
    if (popped && popped !== pop) popped.remove();
    popped = pop;
    document.body.classList.add("pop-open");
    if (info.id === "streams") card(el, info.p, info);
    if (info.id === "streams" && window.streamFacts) streamFacts.card(el, info.p, info);     // map_facts.js
    if (/^poi-/.test(info.id) && info.id !== "poi-more" && window.placeSay && !info.p.__err) placeCard(el, info.p, info);
    if (info.id === "falls" || info.id === "unmapped") fallCard(el, info.p, info, pop);
    if (/^drop\d+$/.test(info.id) && info.p && info.p.s && !info.p.__err) dropCard(el, info.p, info);
    if (window.creekList) creekList.opened(pop, el, info.id, info.fid);
    if (window.mapReport) mapReport.card(el, info);        // map_report.js: "Something wrong or missing here?"
    document.dispatchEvent(new CustomEvent("shell-card", {detail: {el, info}}));     // the card is built, not yet measured: Save (map_saved.js)
    if (narrow()) {
      dragSheet(pop, el);
      // what was tapped stays in sight above the sheet
      const top = window.innerHeight - Math.max(window.innerHeight * 0.56, parseFloat(el.style.getPropertyValue("--pop-h")) || 0), y = info.point && info.point.y;
      if (y != null && y > top - 30) M.panBy([0, Math.round(y - top * 0.5)], {duration: 300});
    }
    setSheet();
    pop.on("close", () => { if (popped === pop) { popped = null; document.body.classList.remove("pop-open"); setSheet(); } });
    document.dispatchEvent(new CustomEvent("shell-popup"));
  }

  window.mapShell = {
    on: false,
    // o: {map, D, FLAT, open(lngLat, point, layerId, props, featureId)}
    init(o) {
      if (this.on) return;
      O = o; M = o.map;
      bar();
      const ofl = regroup();
      const openMenu = menu(ofl);
      homeSheet(openMenu);
      fabs();
      fallsList();
      const mm = $(".mt-measure");
      if (mm) notes.appendChild(mm);      // with the notes (CSS: .shell .mt-measure)
      foldCredits();
      hint();
      setSheet();
      this.on = true;
    },
    popup,
    turned(flat) { O.FLAT = flat; mirrors.forEach(f => f()); },      // the map went over to 2D or 3D (map3d.html)
    // for offline.js: a line under the area in the sheet (kind "ok", "warn" or none; empty text hides it; a tap opens
    // "Save for offline"), the offline entry's second line in the menu, and that entry opened
    status(text, kind) {
      const e = home && $(".sh-status", home);
      if (!e) return;
      e.textContent = text || ""; e.hidden = !text; e.className = "sh-status" + (kind ? " " + kind : "");
      e.onclick = () => openOffline();
      setSheet();
    },
    offlineNote(text) { const e = $("#shell-menu .sh-oflst"); if (e) { e.textContent = text || ""; e.hidden = !text; } },
    openOffline() { openOffline(); },
    // a feature found by the map search (map_search.js), which has already moved the map to it: its sheet opens as a
    // tap's would, and the map stays where it is (a phone's sheet covers the screen's lower 56 %: the search keeps the
    // result above it; body's --sheet is the home sheet's height)
    show(lngLat, id, p, fid) {
      const ll = Array.isArray(lngLat) ? new maplibregl.LngLat(lngLat[0], lngLat[1]) : new maplibregl.LngLat(lngLat.lng, lngLat.lat);
      O.open(ll, null, id, p, fid);
    },
  };
})();
