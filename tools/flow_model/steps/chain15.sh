cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; B=/Users/mac/Fishing/scripts/buildslot.sh
/Users/mac/Fishing/.venv/bin/python -W ignore code/m1_pack.py || exit 1
rm -f out/m3_?.npz out/m3s1?_?.npz out/m3sq_?.npz; zsh $B run zsh code/m3all.sh > out/all15.txt 2>&1; zsh $B run zsh code/m3sq.sh; echo "chain done $(TZ=America/Los_Angeles date +%H:%M:%S)"
