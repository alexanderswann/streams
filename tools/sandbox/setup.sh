#!/bin/zsh
# Make the sandbox repo once (2026-12-02): github.com/alexanderswann/streams-sandbox, public, GitHub Pages from its
# gh-pages branch's docs/ (its only and default branch), holding SANDBOX_HOME/out (build.sh).
#   zsh tools/sandbox/setup.sh [patch ...]       build (build.sh) and make the repo; NOBUILD=1 takes out/ as it is
# The first commit holds the site unedited and gets the tag in SANDBOX_BASE.json (base_tag): port.sh diffs against it,
# refresh.sh starts its branch there. Its clone is SANDBOX_HOME/repo (gh's login pushes: set in the clone's own config).
# No collaborator is added here: the owner invites one in the repo's GitHub settings.
set -u
S=${0:a:h}
P=${FISHING_PROJECT:-${S:h:h}}
SB=${SANDBOX_HOME:-$HOME/fishing-sandbox}
REPO=${SANDBOX_REPO:-alexanderswann/streams-sandbox}
die() { print "STOP: $*"; exit 1; }
gh repo view $REPO > /dev/null 2>&1 && die "$REPO exists already: refresh.sh brings a new build into it"
[[ -n ${NOBUILD:-} ]] || zsh $S/build.sh "$@" || exit 1
OUT=$SB/out; [[ -f $OUT/SANDBOX_BASE.json ]] || die "no $OUT/SANDBOX_BASE.json (build.sh)"
TAG=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['base_tag'])" $OUT/SANDBOX_BASE.json)
gh repo create $REPO --public --description "Sandbox copy of the stream maps for cosmetic changes (not the live site)" \
  > /dev/null || die "gh repo create failed"
R=$SB/repo; rm -rf $R; mkdir -p $R && cd $R || exit 1
git init -q -b gh-pages && git config credential.helper '' && git config --add credential.helper '!gh auth git-credential' &&
  git remote add origin https://github.com/$REPO.git || exit 1
cp -R $OUT/. $R/ || exit 1
git add -A && git commit -q -m "Base build ($TAG): $(python3 -c "
import json,sys; s=json.load(open(sys.argv[1])); print('main', s['main'], ('+ ' + ', '.join(p['name'] for p in s['patches'])) if s['patches'] else '', 'on', ' '.join(s['maps']))" SANDBOX_BASE.json)" || exit 1
git tag -a $TAG -m "The sandbox as built, before any edit (port.sh diffs against this)" || exit 1
git push -q -u origin gh-pages && git push -q origin $TAG || die "the push failed"
# GitHub may turn Pages on by itself when a gh-pages branch arrives (serving its root): then set the folder
gh api -X POST repos/$REPO/pages -f "source[branch]=gh-pages" -f "source[path]=/docs" > /dev/null 2>&1 ||
  gh api -X PUT repos/$REPO/pages -f "source[branch]=gh-pages" -f "source[path]=/docs" > /dev/null ||
  die "GitHub Pages could not be set (repo Settings > Pages: branch gh-pages, folder /docs)"
gh api -X POST repos/$REPO/pages/builds > /dev/null 2>&1      # a build from docs/ (one from the root may have run)
gh repo edit $REPO --default-branch gh-pages > /dev/null 2>&1
print "sandbox: https://github.com/$REPO (site https://alexanderswann.github.io/${REPO#*/}/ in a minute or two), base tag $TAG"
