# Fetch desk

The user does the human step (click a download past a check, sign in, send an email, say yes/no to terms, save a page); scripts do the rest.

- `zsh tools/fetchdesk/process.sh [NOTES_DIR]` - files new downloads (watch.py), turns arrivals into reads (process.py), rebuilds `~/fishing-inbox/fetch-desk.html` (desk.py). NOTES_DIR (the inventory notes folder with needs_user.csv) adds "adds N mi" to the cards.
- Matching a download to its row: macOS download source (kMDItemWhereFroms) -> name from the "Save this page for the maps" bookmark (`fetchdesk-page__<base64 url>.html`) -> a row id in the file name. Anything else stays where it is. Files go to `~/fishing-inbox/user-fetched/<state>/<id>/` (one copy per row sharing the download) and are logged in `~/fishing-inbox/arrivals.csv`.
- zip/shp/gdb/gpkg/geojson -> a `stored_layers.csv` row (how=file, layer `@fetched/<state>/<id>/<file>`) and the inventory row goes needs_user -> read (in-progress). PDFs, pages, CSV, Excel, KML -> `~/fishing-inbox/needs-reader.csv` and the row goes to open. Decisions (`fetchdesk-decisions-*.json`, from the page's Save decisions button): yes -> open, no -> stays needs_user with the refusal on it.
- `install.sh` / `uninstall.sh`: the LaunchAgent (com.alexanderswann.fetchdesk, watches ~/Downloads and ~/fishing-inbox). Not installed by default.
- `selftest.sh`: end-to-end test in a scratch folder with fake downloads (xattr WhereFroms): zip, PDF, page, decisions file, unmatched file.
The desk never opens a browser, never passes a check, never sees a password.
