#!/bin/zsh
# Once: the test site's own repo (public, as GitHub Pages sites are) with Pages serving gh-pages /docs. The user's OK
# for making it was asked first (2026-12-02). Then deploy.sh fills it.
#   zsh tools/test_site/setup.sh
set -u
REPO=${TEST_SITE_REPO:-alexanderswann/streams-test}
H=${TEST_SITE_HOME:-/Users/mac/fishing-test-site}
if ! gh repo view $REPO > /dev/null 2>&1; then
  gh repo create $REPO --public --description "Test version of the stream maps (not the live site: alexanderswann.github.io/streams)" || exit 1
fi
mkdir -p $H; rm -rf $H/site.new
git init -q -b gh-pages $H/site.new && cd $H/site.new || exit 1
mkdir docs && echo '<!doctype html><meta name="robots" content="noindex"><title>Stream maps (test version)</title><p>The test site is being set up.' > docs/index.html
git add docs && git commit -q -m "Test site: placeholder" && git remote add origin https://github.com/$REPO.git || exit 1
# the keychain's GitHub credential may be the live repo's alone: this repo pushes with gh's login (its own config)
git config credential.helper '' && git config --add credential.helper '!gh auth git-credential' && git push -q -f origin gh-pages || exit 1
cd $H && { [[ -e site ]] || mv site.new site; } && rm -rf site.new
gh api -X POST repos/$REPO/pages -f "source[branch]=gh-pages" -f "source[path]=/docs" > /dev/null 2>&1 ||
  gh api -X PUT repos/$REPO/pages -f "source[branch]=gh-pages" -f "source[path]=/docs" > /dev/null || exit 1
echo "Pages: $(gh api repos/$REPO/pages --jq '.html_url + " (" + (.source.branch) + " " + (.source.path) + ")"')"
