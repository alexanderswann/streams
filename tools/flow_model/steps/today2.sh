# the three test maps filled without the rivers never opened, for the second blind test. argv 1: closed or rehearsal.csv; 2: folder; then maps. Through the build slot
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; export OMP_NUM_THREADS=1 PYTHONWARNINGS=ignore; H=$1; O=$2; shift 2; mkdir -p $O
for m in $@; do B=/Users/mac/Fishing/local/test3-$m/output/$m; [ $m = lexington_va ] && B=/Users/mac/Fishing/local/test4-$m/output/$m
nice /Users/mac/Fishing/.venv/bin/python -W ignore prod/train.py $m --built $B --raw /Users/mac/Fishing/local/test5-$m/data/raw/$m/_shared --out $O --keep raw/keep --prism raw/prism.npz --hide $H --before none | tail -4 | cut -c1-200 || exit 1; done; echo done
