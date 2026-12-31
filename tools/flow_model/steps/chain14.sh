cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; B=/Users/mac/Fishing/scripts/buildslot.sh
zsh $B run zsh code/tables2.sh > out/tables.txt 2>&1; grep -q "^done" out/tables.txt || { echo "tables stopped"; exit 1; }
rm -f out/m3_?.npz out/m3s1?_?.npz out/m3sq_?.npz; zsh $B run zsh code/m3all.sh > out/all14.txt 2>&1; zsh $B run zsh code/m3sq.sh; echo "chain done $(TZ=America/Los_Angeles date +%H:%M:%S)"
