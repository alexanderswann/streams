#!/bin/zsh
# The sandbox's files, built (setup.sh and refresh.sh run it; 2026-12-02, the user: "I want my brother to be able to make
# cosmetic changes to a sandbox version of the site, I might want to add some of his changes to the site").
#   zsh tools/sandbox/build.sh [patch ...]       main + these patches, on SANDBOX_MAPS (default lexington_va central_vt)
# The site is built as the test site's is (tools/test_site/deploy.sh, LOCAL=1 NO_PUSH=1: in SANDBOX_HOME, default
# ~/fishing-sandbox, from the newest baselines/pub_*, page code by the page-only fast path, a local page check), marked
# as the sandbox (inject.py INJECT_KIND=sandbox: a purple SANDBOX bar, noindex, storage prefix "streams-sandbox/"), then
# laid out in SANDBOX_HOME/out/ as the sandbox repo holds it:
#   docs/              the site (GitHub Pages serves this folder). sw.js is the site's own kill switch
#                      (scripts/web/sw-passthrough.js): no offline copies, so an edit shows at the next load;
#   .base-src/scripts/ the page code the site was built from (scripts/*.html, *.js, *.css, scripts/web/): port.sh
#                      traces edits back to it;
#   SANDBOX_BASE.json  what it is: main, the patches (name, md5), the baseline, the maps, when; base_tag names the git
#                      tag setup.sh / refresh.sh put on the commit that holds it unedited;
#   README.md          the guide for the person editing it (tools/sandbox/README.sandbox.md, filled in);
#   serve.py           scripts/serve.py, to see the site on one's own computer (python's http.server sends no ranges).
set -u
S=${0:a:h}
P=${FISHING_PROJECT:-${S:h:h}}
PY=$P/.venv/bin/python
SB=${SANDBOX_HOME:-$HOME/fishing-sandbox}
MAPS=${SANDBOX_MAPS:-lexington_va central_vt}
REPO=${SANDBOX_REPO:-alexanderswann/streams-sandbox}
URL=https://alexanderswann.github.io/${REPO#*/}/
TAG=base-$(TZ=America/Los_Angeles date +%Y%m%d-%H%M)
mkdir -p $SB || exit 1
TEST_SITE_HOME=$SB TEST_MAPS=$MAPS TEST_SITE_REPO=$REPO INJECT_KIND=sandbox LOCAL=1 NO_PUSH=1 FISHING_PROJECT=$P \
  zsh ${S:h}/test_site/deploy.sh "$@" || { print "build.sh: the site build stopped (above)"; exit 1; }   # this checkout's
OUT=$SB/out; rm -rf $OUT; mkdir -p $OUT/.base-src/scripts || exit 1
cp -R $SB/site/docs $OUT/docs || exit 1
cp $SB/root/scripts/web/sw-passthrough.js $OUT/docs/sw.js || exit 1
cp $SB/root/scripts/serve.py $OUT/serve.py || exit 1      # a local server that sends byte ranges (the maps' tiles)
(cd $SB/root/scripts && cp *.html *.js *.css(N) $OUT/.base-src/scripts/ && cp -R web $OUT/.base-src/scripts/web) || exit 1
$PY - $OUT $TAG $URL "$S/README.sandbox.md" <<'EOF' || exit 1
import json, os, sys
out, tag, url, tmpl = sys.argv[1:5]
st = json.load(open(os.path.join(out, "docs", "test-site.json")))
base = {"base_tag": tag, "main": st["main"], "patches": st["patches"], "baseline": st["baseline"], "maps": st["maps"],
        "built": st["deployed"], "rebuilt": st["rebuilt"], "url": url}
json.dump(base, open(os.path.join(out, "SANDBOX_BASE.json"), "w"), indent=1)
maps = "".join(f"- {m}: {url}{m}/stream_map.html (3D: {url}{m}/stream_map_3d.html; creek profiles: {url}{m}/profiles.html)\n"
               for m in st["maps"])
t = open(tmpl).read().replace("{URL}", url).replace("{MAPS}", maps).replace("{TAG}", tag).replace(
    "{MAIN}", st["main"]).replace("{FIRST}", st["maps"][-1])
open(os.path.join(out, "README.md"), "w").write(t)
EOF
print "build.sh: $OUT ($(du -sh $OUT/docs | cut -f1) site), base tag $TAG"
