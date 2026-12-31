# every open river hidden, three splits (3: what the tests use; 11, 12: for the choice), by the production path. SEED by SEED, 4 workers
for s in 3 11 12; do SEED=$s zsh code/m3.sh || exit 1; echo split $s $(TZ=America/Los_Angeles date +%H:%M) $(cat out/m3_[0-3].txt | grep -c Error); done
