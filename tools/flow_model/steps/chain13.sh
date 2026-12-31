# after w8: tables with the lows as before (out/v13) and with the new ones (out, prod), then both on the same hidden groups
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; B=/Users/mac/Fishing/scripts/buildslot.sh
VISITS=old zsh $B run zsh code/tables2.sh > out/tables_old.txt 2>&1; grep -q "^done" out/tables_old.txt || { echo "old tables stopped"; exit 1; }
mkdir -p out/v13/out; rm -f out/v13/out/m3*.npz; cp -c out/p.npz out/v13/out/; rm -rf out/v13/prod; cp -R prod out/v13/prod; ln -sfn "$PWD/code" out/v13/code; ln -sfn "$PWD/raw" out/v13/raw
zsh $B run zsh code/tables2.sh > out/tables.txt 2>&1; grep -q "^done" out/tables.txt || { echo "new tables stopped"; exit 1; }
rm -f out/m3_?.npz out/m3s1?_?.npz; zsh $B run zsh code/m3all.sh > out/all14.txt 2>&1; zsh $B run zsh code/m3at.sh out/v13 > out/all_v13.txt 2>&1
echo "chain done $(TZ=America/Los_Angeles date +%H:%M:%S)"; ls out/m3_?.npz out/m3s1?_?.npz | wc -l; ls out/v13/out/m3*.npz | wc -l
