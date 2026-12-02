#!/bin/zsh
# The sandbox's edits as candidate patches on our source (2026-12-02; port.py does the tracing, its doc says how).
#   zsh tools/sandbox/port.sh [out dir]          default SANDBOX_HOME/port-<time>/: <file>.patch each, and SUMMARY.md
# Reads GitHub's gh-pages (fetched into SANDBOX_HOME/repo; nothing there is changed) against its base tag. The patches
# are on the base's code (main + the patches in SANDBOX_BASE.json); a session rebases them on main and tests them on the
# test site before anything goes live. Exit 3: something is listed in SUMMARY.md to do by hand.
set -u
S=${0:a:h}
P=${FISHING_PROJECT:-${S:h:h}}
SB=${SANDBOX_HOME:-$HOME/fishing-sandbox}
REPO=${SANDBOX_REPO:-alexanderswann/streams-sandbox}
OUT=${1:-$SB/port-$(TZ=America/Los_Angeles date +%Y%m%d-%H%M)}
R=$SB/repo
[[ -d $R/.git ]] || git clone -q https://github.com/$REPO.git $R || { print "STOP: could not clone $REPO"; exit 1; }
git -C $R fetch -q --tags origin || { print "STOP: fetch"; exit 1; }
$P/.venv/bin/python $S/port.py $R origin/gh-pages $OUT
rc=$?
print "port: $OUT"
exit $rc
