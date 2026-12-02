#!/bin/zsh
# What the test site holds: what GitHub Pages serves now and the last deploy from this Mac (TEST_SITE_HOME/state.json).
#   zsh tools/test_site/status.sh
H=${TEST_SITE_HOME:-/Users/mac/fishing-test-site}
REPO=${TEST_SITE_REPO:-alexanderswann/streams-test}
URL=https://alexanderswann.github.io/${REPO#*/}/
show() { /Users/mac/Fishing/.venv/bin/python -c '
import json, sys
d = json.loads(sys.stdin.read())
print("  deployed %s: main %s, baseline %s, maps %s" % (d["deployed"], d["main"], d["baseline"], " ".join(d["maps"])))
for p in d["patches"] or [{"name": "none (plain main)", "md5": ""}]:
    print("  patch " + p["name"] + (" (md5 %s)" % p["md5"] if p["md5"] else ""))
for m, r in d["rebuilt"].items():
    print("  %s: %s" % (m, r))'; }
echo "test site: $URL"
live=$(curl -s --max-time 30 "${URL}test-site.json?nocache=$RANDOM")
if [[ $live == \{* ]]; then echo "served now:"; print -r -- $live | show; else echo "served now: nothing (no test-site.json at $URL)"; fi
if [[ -f $H/state.json ]]; then
  [[ $(<$H/state.json) == $live ]] && echo "(= the last deploy from this Mac)" || { echo "last deploy from this Mac:"; show < $H/state.json; }
fi
[[ -d $H/.lock ]] && echo "a deploy is running now (or one stopped: $H/.lock)"
exit 0
