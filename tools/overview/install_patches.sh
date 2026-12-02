#!/bin/zsh
# Install reviewed patches on main, one commit each, in the order given (the overview session's; in the repo since
# 2026-12-01).
#   zsh tools/overview/install_patches.sh <expected HEAD> <patch>:<md5>:<message file> ...
# Stops before touching anything if HEAD is not the expected commit, scripts/, tools/ or audit/scripts/ have local
# changes (or any file a patch touches does: git add would commit them with it), a pipeline step runs in the project
# folder, or a patch's md5 differs from the one reviewed. Each patch must apply cleanly on the commit before it
# (git apply --check), and every script must compile and read no name that nothing binds (audit/scripts/undef_names.py)
# after the last one.
#   env REPO   the work tree to install in (default: the project this file is in)
set -u
REPO=${REPO:-${0:a:h:h:h}}; cd $REPO || exit 1
PY=$REPO/.venv/bin/python
source ${0:a:h:h:h}/scripts/oscompat.sh     # os_cwd, os_md5 (macOS and Linux)
(( $# >= 2 )) || { echo "usage: install_patches.sh <expected HEAD> <patch>:<md5>:<message file> ..."; exit 2; }
want=$1; shift
head=$(git rev-parse --short HEAD)
[[ $(git rev-parse --abbrev-ref HEAD) == main ]] || { echo "STOP: not on main"; exit 1; }
[[ $head == ${want[1,7]}* || $want == ${head}* ]] || { echo "STOP: HEAD is $head, expected $want"; exit 1; }
git diff --quiet -- scripts tools audit/scripts && git diff --cached --quiet -- scripts tools audit/scripts ||
  { echo "STOP: scripts/, tools/ or audit/scripts/ have local changes"; git status --short scripts tools audit/scripts; exit 1; }
for p in $(pgrep -f 'python.* [0-9][0-9a-z_]*\.py'); do
  cwd=$(os_cwd $p)
  [[ $cwd == $REPO/scripts ]] && { echo "STOP: a pipeline step runs in the project: $(ps -o command= -p $p)"; exit 1; }
done
for spec in "$@"; do
  f=${spec%%:*}; rest=${spec#*:}; sum=${rest%%:*}; msg=${rest#*:}
  [[ -f $f && -f $msg ]] || { echo "STOP: missing $f or $msg"; exit 1; }
  [[ -n $sum && $(os_md5 "$f") == ${sum}* ]] || { echo "STOP: md5 of $(basename $f) is $(os_md5 "$f"), reviewed ${sum:-none}"; exit 1; }
  for g in ${(f)"$(git apply --numstat "$f" | cut -f3-)"}; do
    [[ -n $(git status --porcelain -- "$g") ]] && { echo "STOP: $g, which $(basename $f) touches, has local changes"; exit 1; }
  done
done
for spec in "$@"; do
  f=${spec%%:*}; rest=${spec#*:}; msg=${rest#*:}
  git apply --check "$f" || { echo "STOP: $(basename $f) does not apply on $(git rev-parse --short HEAD)"; exit 1; }
  files=(${(f)"$(git apply --numstat "$f" | cut -f3-)"})
  git apply "$f" || { echo "STOP: applying $(basename $f) failed"; exit 1; }
  git add -A -- $files || exit 1          # -A: a patch that deletes a file stages the deletion too
  m=$(mktemp); sed -e '/^Co-Authored-By:/d' "$msg" | sed -e :a -e '/^\n*$/{$d;N;ba' -e '}' > $m
  printf '\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n' >> $m
  git commit -q -F $m || { echo "STOP: commit of $(basename $f) failed"; rm -f $m; exit 1; }
  rm -f $m
  echo "committed $(git rev-parse --short HEAD) from $(basename $f): ${#files} files"
done
$PY -m py_compile scripts/*.py && echo "all scripts compile" || { echo "STOP: a script does not compile"; exit 1; }
u=$(mktemp); $PY audit/scripts/undef_names.py scripts > $u; r=$?; tail -3 $u; rm -f $u
(( r == 0 )) || { echo "STOP: a script reads a name nothing binds"; exit 1; }
git log --oneline -$(( $# + 1 ))
