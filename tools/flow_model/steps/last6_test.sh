# the last step tried on the test5 builds as they are: must give the files already handed over (Vermont 96f0d4b7, Virginia's trial 6ccdf7d0); then with every low flow of Virginia's cards moved by lot, as the sixth's will be
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; L=/Users/mac/Fishing/local
for m in central_vt lexington_va; do t=$SECONDS; zsh code/last6.sh $m $L/test5-$m/output/$m; echo "== $m $((SECONDS-t)) s"; done
