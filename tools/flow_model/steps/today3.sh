# the three test maps filled without the closed rivers (and the rehearsal's), then the old model asked for them: through the build slot. argv 1: closed or rehearse
cd /Users/mac/Fishing/local/work.noindex/flow-model; export OMP_NUM_THREADS=1 PYTHONWARNINGS=ignore; V=/Users/mac/Fishing/.venv/bin/python; C=/Users/mac/miniconda3/bin/python
[ "$1" = rehearse ] && { H=rehearsal.csv; O=out/reh; A=rehearse; } || { H=closed; O=out/today; A=; }
mkdir -p $O; for m in central_vt jackson lexington_va; do B=/Users/mac/Fishing/local/test5-$m/output/$m; [ $m = lexington_va ] && B=/Users/mac/Fishing/local/test5-$m/output/$m; $V -W ignore prod/train.py $m --built $B --out $O --keep raw/keep --prism raw/prism.npz --hide $H --before none; done
$C code/old_closed.py $A
