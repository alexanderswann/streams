// A trail's card, the same on every page: what it is, who keeps it, and one statement on bikes with its reason, what is said against it, its months and
// whose rule it is (02d_trails.py, bikerules.py; the properties: 06_map.py). lbl: the map's own words (bike_rules, trail_read).
(function () {
  "use strict";
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const BIKE = {yes: "Open to bikes", likely: "Likely OK for bikes", unlikely: "Probably no bikes", no: "No bikes", unknown: "Unknown"};
  const SHORT = {"U.S. Forest Service": "USFS", "National Park Service": "NPS", "California State Parks": "CA State Parks"};
  const day = d => { const [y, m, n] = String(d).split("-").map(Number); return `${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1]} ${n}, ${y}`; };

  // "Bikes: No bikes (posted no bikes; the park says bikes may use it) · MTB difficulty S1", then the months, the e-bikes and the published rule
  function bikes(p, lbl) {
    if (!p.b || p.cl) return "";             // (closed to everybody, or closed: the card says that alone)
    const lab = BIKE[p.b] || p.b, why = p.b === "unknown" ? "" : String(p.bw || "").replace(/:\s*(no bikes|open to bikes)$/i, "");
    const say = [why.toLowerCase() === lab.toLowerCase() ? "" : why, p.bo || ""].filter(Boolean).join("; ");
    const rule = p.br == null ? null : (lbl.bike_rules || [])[Math.round(p.br)];
    return `<span style="color:${p.b === "no" ? "#c92a2a" : p.b === "yes" ? "#2b8a3e" : "inherit"}">Bikes: ${esc(lab)}</span>` +
      (say ? ` <span class="dm">(${esc(say)})</span>` : "") + (p.mtb ? ` · MTB difficulty S${esc(p.mtb)}` : "") +
      ([p.bt, p.eb].some(Boolean) ? `<br>${[p.bt, p.eb].filter(Boolean).map(esc).join(" · ")}` : "") +
      (rule ? `<br><span class="dm">Rule: ${rule.u ? `<a href="${esc(rule.u)}" target="_blank" rel="noopener">${esc(rule.s)}</a>` : esc(rule.s)}, read ${day(rule.d)}</span>` : "");
  }

  // the day we read what the card rests on: OpenStreetMap's line, the agency's record
  function read(p, lbl) {
    const t = lbl.trail_read;
    if (!t) return "";
    const ndt = "USGS National Digital Trails", mine = Object.keys(t).filter(k => p.of && (k === p.of || SHORT[k] === p.of));
    const from = (p.src ? [] : ["OpenStreetMap"]).concat(p.of || p.g ? (mine.length ? mine : p.g && !p.of ? ["U.S. Forest Service"] : [ndt]) : []).filter(k => t[k]);
    return from.length ? `<span class="dm">Read: ${from.map(k => `${esc(k)} ${day(t[k])}`).join(" · ")}</span>` : "";
  }

  window.trailCard = function (p, lbl) {
    lbl = lbl || {};
    const fire = p.k === "fire road", cw = String(p.cw || "");
    return `<b>${esc(p.n || (fire ? "Unnamed fire road" : "Unnamed trail"))}</b>` +
      `<div class="dw">${p.wi ? esc(p.wi.replace(/^./, c => c.toUpperCase())) : fire ? (p.g ? "Fire road, gated to cars" : "Fire road / dirt road") : "Trail"}` +
      `${p.rt && p.rt !== p.n ? " · " + esc(p.rt) : ""}</div>` +
      [p.cl ? `<span class='warn'>${/^(closed|listed)/i.test(cw) ? esc(cw.replace(/^./, c => c.toUpperCase())) : cw ? "Closed: " + esc(cw) : "Closed or private"}</span>` : "",
       p.of ? `Official trail · ${esc(p.of)}${p.no ? " #" + esc(p.no) : ""}` : "",
       p.us && !p.wi ? "Open to: " + esc(p.us) : "",
       p.g && !p.cl ? `USFS road ${esc(p.g)}: closed to public vehicles, open on foot` : "",
       p.wi ? "Over snow, in winter. No summer trail is known here, and no way in uses it." : "",
       p.u ? "<span class='dm'>Possibly unofficial: not in agency trail data</span>" : "",
       p.src && !p.wi ? "<span class='dm'>From agency records only; not in OpenStreetMap, may be faint or abandoned</span>" : "",
       p.s ? "Difficulty: " + esc(p.s) : "", p.sf ? "Surface: " + esc(p.sf) : "",
       p.f && !p.u && !p.src ? "Informal or faint trail" : "", p.wi ? "" : bikes(p, lbl), read(p, lbl)].filter(Boolean).join("<br>");
  };
})();
