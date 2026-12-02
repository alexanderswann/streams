# Stream maps: sandbox

This is a copy of the stream maps to play with. Change how things look here: colours, sizes, spacing, wording, the
panels, the popups. Nothing here touches the real site. If you like something, we can carry it over to the real
maps.

**Your copy of the site:** {URL}

{MAPS}
The purple **SANDBOX** tag at the top of each page tells you you're in the copy. Your saved maps and settings here are
kept apart from the real site's.

## How to make a change

**In the browser (easiest).** Open this repository on GitHub and press the `.` key (full stop). A code editor
(VS Code) opens in the browser.

1. Open the file you want in the list on the left (see "Which file does what" below). Find your spot with Ctrl+F
   (⌘F on a Mac).
2. Edit it.
3. Save the edit to GitHub: open the **Source Control** icon on the left, type a few words about the change, then
   click **Commit & Push**.

For one small edit you can also open the file on github.com, click the pencil, edit, then click **Commit changes**.

**On your own computer.** Clone the repository and open it in VS Code. To see the site locally, run this in the
repository's folder:

    python3 serve.py 8000 --directory docs

Then open http://localhost:8000/{FIRST}/stream_map.html. Use this `serve.py`: Python's own `http.server` can't send
the maps' tiles. When you're happy with it, commit and push.

**See it on your phone.** After you commit, GitHub rebuilds the site in about a minute. Open the address above and
reload. Pages can be cached for up to 10 minutes. To see your edit sooner, add `?1` to the end of the address, then
`?2` next time, and so on.

"Save for offline" doesn't work in the sandbox, on purpose: pages always come fresh from the site, so your edits
show at once.

If you break something, nothing is lost. Every commit is kept, and GitHub's History view can bring back an older
version.

## Which file does what

Each map has its own folder in `docs/`, and each folder holds three pages:

- `stream_map.html` is the 2D map, the one that opens first.
- `stream_map_3d.html` is the 3D map. Apart from one line, it is the same file as the 2D map.
- `profiles.html` is the creek profiles page (each creek's height from its head to its mouth).

**Make the same change in both map pages**, the 2D and the 3D, so they stay alike. Do it in both maps too
(`docs/lexington_va/` and `docs/central_vt/`), or tell us which map's version to keep. The map pages are big
(about 400 KB), because the map's code is pasted inside them. Search for the words below to find each part.

| What you want to change | Where (search for this in the map page) |
| --- | --- |
| Search bar, menu, round buttons, the bottom sheet, the panels: colours, sizes, corners, spacing | `shell-css`: the style block of the page layout (the part that starts `// ---- the styles ----`). For example, `#shell-top{` is the search bar, `.sh-sheet{` is the sheet at the bottom, `.sh-chip{` is the round "chip" buttons. |
| A creek's card (what opens when you tap a creek) | `// ---- a stream's popup as a card ----` |
| Waterfalls and swimming holes: card and list | `// ---- waterfalls and swimming holes` |
| Small icons in the buttons and menu | `const IC = {`. Each icon is a small SVG drawing (24×24). |
| Map colours and line widths (trails, roads, outlines, highlights) | `map.addLayer(`. Each layer has `"line-color"` (a colour such as `#1864ab`), `"line-width"` (in pixels) and `"line-opacity"` (0 to 1). |
| How the creeks are coloured (fish score, drainage ...) | `// ---- colour modes + focus ----` |
| Waterfall icons on the map | `function fallIcon(` |
| Popups (small boxes over the map) and the layer panel | `// ---- hover tooltips + popups ----` and `// ---- layer panel ----` |
| Fonts and text sizes | `font:` in the style blocks, for example `body { font: 12px/1.4 system-ui, ...`. Labels on the map use `"text-font"` and `"text-size"`. Map labels can only use fonts that are already in `docs/lib/glyphs/`. |
| Creek profiles page: colours, layout | In `profiles.html`, the `<style>` at the top. The colours are named at its start: `--acc` is the accent blue, `--good` is good water. They are defined again for dark mode just below. |
| Wording | Search for the words you see on the page. |

Colours are written like `#1864ab` (red, green, blue in hex). Any online colour picker gives you these.

**Leave these alone:**

- The lines between `<!--site-mark-...-->` marks. They make the SANDBOX tag.
- The `.base-src/` folder and `SANDBOX_BASE.json`. They record the build you started from, so we can find your
  changes later.
- The data files: `*.js.gz`, `*.pmtiles`, `*_data.js`, `build_stamp.json`.

## What's out of scope (ask us)

These come from our build, not from these pages, so an edit here can't change them:

- the data: which creeks are shown, fish scores, trout species, flows, walking times
- new map layers, new areas, the map tiles
- anything about the live site itself

Ask, and we'll build it into the real maps if it makes sense.

## Updates

When the real maps get a newer build, we'll send it here as a **pull request**. You'll see it under Pull requests.
Merging it keeps your edits wherever the new build didn't change the same lines. If GitHub says there are conflicts,
leave it open and tell us.

Started from: tag `{TAG}` (main `{MAIN}`).
