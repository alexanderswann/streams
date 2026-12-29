// "Report or request" on the area maps (the user, 2026-12-28: "make the request form much easier, maybe we just make it
// a google form"): a line in the menu and one at the foot of every card (map_shell.js) open the user's Google form in a
// new tab, with the place filled in. No account is needed to answer it, and the answers go to the user's own form: they
// are not public. The visitor sees what was filled in, and can change it, before anything is sent.
//   from a card  the place's name, the map's name and a link to that spot on this map
//   the menu     the map's name alone: no point, since the middle of the screen may be where the visitor stands
// FORM: the form's address, and the ids of its first and third questions, made 2026-12-28 ("Get pre-filled link" in the form's menu gives
// a link with entry.<id>=...). A question deleted and made again gets a new id. While u is empty there is no button.
(function () {
  const FORM = {u: "https://docs.google.com/forms/d/e/1FAIpQLScJLMUB4PDreGEqcsMj4Z3CAsLaC4ia_riaVok8wfF7xcE6yw/viewform",
                about: "549533791",       // the id of "What is it about?"
                place: "1820681215"};     // the id of "Place on the map (filled in for you if you came from a map)"
  const WRONG = "Something on the map is wrong";          // the choice a card's link ticks, word for word as in the form
  if (!FORM.u) return;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const area = () => document.title.replace(/ · [23]D$/, "").trim();
  function url(place, about) {
    const q = new URLSearchParams({usp: "pp_url"});
    if (about && FORM.about) q.set("entry." + FORM.about, about);
    if (place && FORM.place) q.set("entry." + FORM.place, place);
    return FORM.u + "?" + q;
  }
  window.mapReport = {
    url,
    open() { window.open(url(area()), "_blank", "noopener"); },
    // the line at the foot of a card (map_shell.js popup()); info: {lngLat, p: the feature's properties}
    card(el, info) {
      const c = el.querySelector(".maplibregl-popup-content"), ll = info.lngLat, p = info.p || {};
      if (!c || c.querySelector(".sh-tell")) return;
      const b = c.querySelector(".sh-name, .pp > b, b"), name = String(p.n || p.name || (b && b.textContent) || "").replace(/\s+/g, " ").trim();
      const at = ll ? ` · ${location.origin}${location.pathname}#${ll.lat.toFixed(5)},${ll.lng.toFixed(5)},15` : "";
      const d = document.createElement("div");
      d.className = "sh-tell";
      d.innerHTML = `<a target="_blank" rel="noopener" href="${esc(url((name ? name.slice(0, 80) + " · " : "") + area() + at, WRONG))}">Something wrong or missing here? Tell us</a>`;
      c.appendChild(d);
    },
  };
  const st = document.createElement("style");
  st.textContent = ".sh-tell{margin-top:10px;border-top:1px solid #e3e7ec;font:13px system-ui,sans-serif}" +
    ".sh-tell a{display:flex;align-items:center;min-height:44px;color:#1864ab;text-decoration:none}.sh-tell a:hover{text-decoration:underline}";
  document.head.appendChild(st);
})();
