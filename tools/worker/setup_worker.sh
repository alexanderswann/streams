#!/usr/bin/env bash
# Set up a Linux build machine for the maps (2026-12-01): the Windows laptop's WSL2 Ubuntu, or any fresh Ubuntu. Run it
# as the user who will build (not root), from anywhere; it asks for the sudo password once, for apt. Safe to run again:
# each part checks what is there and only does what is missing. README.md beside this file says what comes after.
#   bash setup_worker.sh            (fetch it first with: curl -fsSLO https://raw.githubusercontent.com/alexanderswann/streams/main/tools/worker/setup_worker.sh)
# What it does:
#   1. apt packages: zsh, git, rsync, curl, build tools, procps/psmisc, unzip, perl (shasum)
#   2. Miniforge (~/miniforge3) and a Python 3.11.5 environment in it, like the Mac's miniconda Python 3.11.5
#   3. the project: git clone of github.com/alexanderswann/streams, main, into FISHING_ROOT (default ~/Fishing)
#   4. .venv in it from that Python, with requirements.txt exactly (the Mac's pip freeze), checked afterwards: the same
#      package versions, and the same GDAL, PROJ and GEOS the Mac's wheels carry (a mismatch is said loudly)
#   5. the data folders, and the lidar store (LIDAR_STORE, default ~/fishing-lidar/lidar_tiles_2m: the Mac keeps it on
#      its external drive) on this machine's own disk
#   6. ~/.config/fishing/worker.env (FISHING_ROOT, LIDAR_STORE), read by zsh (~/.zshenv), bash and tools/worker/*.sh
#   7. a shallow copy of the live site (gh-pages) in publish/streams-site, so the build check compares lines, scores and
#      outlets with the live maps as on the Mac (SITE=0 leaves it out: then those comparisons are skipped)
#   8. the two private key files, by existence only: ~/.config/usgs/api_key and ~/.config/fcc/bdc_api. They are never
#      read, printed or copied here; you put them there yourself (README.md)
#   9. a smoke test: every script compiles, the libraries load, numba compiles, the drivers parse
#   env FISHING_ROOT, LIDAR_STORE, SITE=0, PYVER (default 3.11.5), WORKER_BRANCH (default main: a branch to build
#       instead, e.g. worker-setup to test these scripts before they are on main; kept in worker.env for build_map.sh)
# A Claude session on the laptop may run it: where sudo needs a password, step 1 prints the apt command for the user
# to run in the Ubuntu window, and stops.
set -euo pipefail
FISHING_ROOT=${FISHING_ROOT:-$HOME/Fishing}
LIDAR_STORE=${LIDAR_STORE:-$HOME/fishing-lidar/lidar_tiles_2m}
REPO=https://github.com/alexanderswann/streams.git
PYVER=${PYVER:-3.11.5}
BRANCH=${WORKER_BRANCH:-main}
MF=$HOME/miniforge3
ENVP=$MF/envs/fishing-py
say() { printf '\n== %s\n' "$*"; }
problems=()

[[ $(uname -s) == Linux ]] || { echo "setup_worker.sh is for Linux (WSL2 Ubuntu); this is $(uname -s)"; exit 2; }
(( EUID != 0 )) || { echo "run it as the user who will build, not as root (it uses sudo for apt only)"; exit 2; }

say "1. apt packages"
need=(zsh git rsync curl ca-certificates build-essential procps psmisc unzip bzip2 perl lsof openssh-client)
missing=()
for p in "${need[@]}"; do dpkg -s "$p" > /dev/null 2>&1 || missing+=("$p"); done
if (( ${#missing[@]} )); then
  if sudo -n true 2> /dev/null || [[ -t 0 ]]; then
    sudo apt-get update -qq && sudo apt-get install -y -qq "${missing[@]}"
  else
    echo "missing: ${missing[*]}. sudo needs your password: in the Ubuntu window, run"
    echo "  sudo apt-get update && sudo apt-get install -y ${missing[*]}"
    echo "then run setup_worker.sh again."
    exit 1
  fi
else
  echo "all there"
fi

say "2. Miniforge and Python $PYVER"
if [[ ! -x $MF/bin/conda ]]; then
  arch=$(uname -m)
  t=$(mktemp -d); curl -fsSL -o $t/mf.sh "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-$arch.sh"
  bash $t/mf.sh -b -p $MF; rm -rf $t
fi
if [[ ! -x $ENVP/bin/python ]]; then
  $MF/bin/conda create -y -q -p $ENVP "python=$PYVER" pip ||
    { echo "no python=$PYVER on conda-forge: taking the newest 3.11"; $MF/bin/conda create -y -q -p $ENVP "python=3.11" pip; }
fi
got=$($ENVP/bin/python -c 'import sys; print(sys.version.split()[0])')
echo "python $got at $ENVP/bin/python"
[[ $got == "$PYVER" ]] || problems+=("Python is $got, the Mac's is $PYVER")

say "3. the project in $FISHING_ROOT (branch $BRANCH)"
if [[ ! -d $FISHING_ROOT/.git ]]; then
  git clone -q --branch $BRANCH $REPO "$FISHING_ROOT"
else
  git -C "$FISHING_ROOT" fetch -q origin "$BRANCH:refs/remotes/origin/$BRANCH"
  if [[ -n $(git -C "$FISHING_ROOT" status --porcelain --untracked-files=no) ]]; then
    problems+=("$FISHING_ROOT has local changes: left as it is")
  elif [[ $(git -C "$FISHING_ROOT" rev-parse --abbrev-ref HEAD) != "$BRANCH" ]]; then
    git -C "$FISHING_ROOT" checkout -q -B "$BRANCH" "origin/$BRANCH"     # no local changes: nothing is lost
  else
    git -C "$FISHING_ROOT" merge -q --ff-only "origin/$BRANCH" || problems+=("$BRANCH here has commits origin/$BRANCH lacks")
  fi
fi
echo "code $(git -C "$FISHING_ROOT" log -1 --format='%h %s' | cut -c1-100)"

say "4. .venv with requirements.txt"
cd "$FISHING_ROOT"
[[ -x .venv/bin/python ]] || $ENVP/bin/python -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q --prefer-binary -r requirements.txt
want=$(grep -v -E '^\s*(#|$)' requirements.txt | tr 'A-Z_' 'a-z-' | sort)
have=$(.venv/bin/python -m pip freeze | tr 'A-Z_' 'a-z-' | sort)
if [[ $want == "$have" ]]; then
  echo "pip freeze = requirements.txt ($(wc -l <<< "$want") packages)"
else
  echo "pip freeze differs from requirements.txt (< wanted, > here):"; diff <(echo "$want") <(echo "$have") || true
  problems+=("pip freeze differs from requirements.txt")
fi
# The libraries inside the wheels, as on the Mac (2026-12-01: python 3.11.5; rasterio's GDAL 3.10.3 and PROJ 9.7.1,
# pyogrio's GDAL 3.12.4, pyproj's PROJ 9.5.1, shapely's GEOS 3.14.1). The Mac's numpy uses Apple's Accelerate for
# linear algebra and Linux's OpenBLAS: the same versions can differ in a last digit there (README.md).
libs=$(.venv/bin/python - <<'PY'
import rasterio, pyogrio, pyproj, shapely
from rasterio import _env
want = {"rasterio GDAL": "3.10.3", "rasterio PROJ": "9.7.1", "pyogrio GDAL": "3.12.4", "pyproj PROJ": "9.5.1",
        "shapely GEOS": "3.14.1"}
have = {"rasterio GDAL": rasterio.__gdal_version__, "rasterio PROJ": ".".join(map(str, _env.get_proj_version())),
        "pyogrio GDAL": pyogrio.__gdal_version_string__, "pyproj PROJ": pyproj.proj_version_str,
        "shapely GEOS": shapely.geos_version_string}
for k in want:
    print(f"{k} {have[k]}" + ("" if have[k] == want[k] else f"  MISMATCH: the Mac's is {want[k]}"))
PY
)
echo "$libs"
grep -q MISMATCH <<< "$libs" && problems+=("a library version differs from the Mac's (above)")

say "5. data folders and the lidar store"
mkdir -p data/raw/_national data/derived output audit/tables audit/cache "$LIDAR_STORE"
echo "lidar store $LIDAR_STORE ($(df -h --output=avail "$LIDAR_STORE" | tail -1 | tr -d ' ') free on its disk)"

say "6. ~/.config/fishing/worker.env"
mkdir -p ~/.config/fishing
cat > ~/.config/fishing/worker.env <<EOF
# written by tools/worker/setup_worker.sh: where the project and the lidar store are on this build machine
export FISHING_ROOT="$FISHING_ROOT"
export LIDAR_STORE="$LIDAR_STORE"
export WORKER_BRANCH="$BRANCH"
EOF
for rc in ~/.zshenv ~/.bashrc; do
  grep -q 'fishing/worker.env' $rc 2>/dev/null || echo '[ -f ~/.config/fishing/worker.env ] && . ~/.config/fishing/worker.env' >> $rc
done
echo "FISHING_ROOT=$FISHING_ROOT LIDAR_STORE=$LIDAR_STORE WORKER_BRANCH=$BRANCH (read by zsh, bash and tools/worker/*.sh)"

say "7. the live site, for the build check's comparisons"
if [[ ${SITE:-1} == 0 ]]; then
  echo "left out (SITE=0): the build check then has no live maps to compare with"
elif [[ -d publish/streams-site/.git ]]; then
  git -C publish/streams-site fetch -q --depth 1 origin gh-pages && git -C publish/streams-site reset -q --hard FETCH_HEAD
  echo "updated: $(git -C publish/streams-site log -1 --format='%h %cd' --date=short)"
else
  git clone -q --depth 1 --branch gh-pages --single-branch $REPO publish/streams-site
  echo "cloned: $(git -C publish/streams-site log -1 --format='%h %cd' --date=short) ($(du -sh publish/streams-site | cut -f1))"
fi

say "8. the private key files (existence only; never read or copied here)"
for k in ~/.config/usgs/api_key ~/.config/fcc/bdc_api; do
  if [[ -s $k ]]; then
    echo "present: $k$( [[ $(stat -c %a $k) == 600 ]] || echo "  (tip: chmod 600 $k)")"
  else
    echo "MISSING: $k"; problems+=("missing key file $k (README.md: copy it from the Mac yourself)")
  fi
done

say "9. smoke test"
.venv/bin/python -m compileall -q scripts audit/scripts > /dev/null && echo "every script compiles"
.venv/bin/python - <<'PY'
import numpy as np, numba, geopandas, rasterio, pyogrio, pysheds, scipy, skimage, matplotlib, folium, networkx, pypdf
from numba import njit
@njit(cache=False)
def f(a):
    s = 0.0
    for x in a:
        s += x * x
    return s
assert f(np.arange(4.0)) == 14.0
print("libraries load; numba compiles")
PY
for f in scripts/*.sh tools/overview/*.sh tools/worker/*.sh audit/scripts/*.sh; do zsh -n "$f" 2>/dev/null || bash -n "$f" 2>/dev/null || problems+=("$f does not parse"); done
echo "drivers parse"
echo "machine: $(nproc) cores, $(free -g | awk '/^Mem/ {print $2}') GB memory (WSL2 takes half of Windows' by default: .wslconfig, README.md), $(df -h --output=avail "$FISHING_ROOT" | tail -1 | tr -d ' ') free disk"

echo
if (( ${#problems[@]} )); then
  echo "SETUP DONE WITH ${#problems[@]} PROBLEM(S):"; printf '  - %s\n' "${problems[@]}"; exit 1
fi
echo "SETUP OK. Build a map with: zsh $FISHING_ROOT/tools/worker/build_map.sh <area>   (README.md)"
