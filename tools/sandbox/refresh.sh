#!/bin/zsh
# Bring a newer build into the sandbox as a pull request, never over the edits made there (2026-12-02).
#   zsh tools/sandbox/refresh.sh [patch ...]     build (build.sh) and open the pull request; NOBUILD=1 takes out/ as it is,
#                                                NO_PR=1 pushes the branch and tag only
# The new build goes on a branch refresh-<time> that starts at the sandbox's current base tag (the site as it was built,
# before any edit), and gets its own base tag. Merging the pull request into gh-pages is then git's three-way merge: the
# edits made since the base are kept wherever the new build didn't change the same lines; where it did, GitHub shows
# the conflict and nothing is merged until someone settles it. After the merge, SANDBOX_BASE.json names the new base,
# so port.sh compares with the new build.
set -u
S=${0:a:h}
SB=${SANDBOX_HOME:-$HOME/fishing-sandbox}
REPO=${SANDBOX_REPO:-alexanderswann/streams-sandbox}
die() { print "STOP: $*"; exit 1; }
[[ -n ${NOBUILD:-} ]] || zsh $S/build.sh "$@" || exit 1
OUT=$SB/out; [[ -f $OUT/SANDBOX_BASE.json ]] || die "no $OUT/SANDBOX_BASE.json (build.sh)"
TAG=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['base_tag'])" $OUT/SANDBOX_BASE.json)
R=$SB/repo
if [[ ! -d $R/.git ]]; then
  git -c credential.helper= -c 'credential.helper=!gh auth git-credential' clone -q https://github.com/$REPO.git $R ||
    die "could not clone $REPO"
  git -C $R config credential.helper '' && git -C $R config --add credential.helper '!gh auth git-credential'
fi
cd $R || exit 1
[[ -z $(git status --porcelain) ]] || die "$R has changes of its own: look first"
git fetch -q --tags origin || die "fetch"
OLD=$(git show origin/gh-pages:SANDBOX_BASE.json | python3 -c "import json,sys; print(json.load(sys.stdin)['base_tag'])") ||
  die "no SANDBOX_BASE.json on gh-pages"
B=refresh-${TAG#base-}
git checkout -q -B $B $OLD || die "no tag $OLD"
git rm -r -q --cached . > /dev/null; find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
cp -R $OUT/. $R/ || exit 1
git add -A && git commit -q -m "New build ($TAG), from $OLD: $(python3 -c "
import json,sys; s=json.load(open(sys.argv[1])); print('main', s['main'], ('+ ' + ', '.join(p['name'] for p in s['patches'])) if s['patches'] else '', 'on', ' '.join(s['maps']))" SANDBOX_BASE.json)" ||
  die "nothing changed since $OLD"
git tag -a $TAG -m "The sandbox as built, before any edit (port.sh diffs against this)" || exit 1
git push -q origin $B $TAG || die "the push failed"
[[ -n ${NO_PR:-} ]] && { git checkout -q --detach origin/gh-pages; print "refresh: branch $B pushed, base tag $TAG (NO_PR: no pull request)"; exit 0; }
url=$(gh pr create --repo $REPO --base gh-pages --head $B --title "New build of the site ($TAG)" --body "A newer build of the maps (see SANDBOX_BASE.json). Merging keeps your edits wherever the new build didn't change the same lines; if GitHub says there are conflicts, leave this open and ask.

Made by tools/sandbox/refresh.sh.") || die "gh pr create failed (the branch $B is pushed)"
git checkout -q --detach origin/gh-pages
print "refresh: $url (branch $B, base tag $TAG)"
