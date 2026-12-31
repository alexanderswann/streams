#!/bin/zsh
# the whole weather test, after get.py is done: all.sh -> judge.txt, steps.txt
cd /Users/mac/Fishing/local/work.noindex/live-score/wx || exit 1; P=/Users/mac/miniconda3/bin/python3; V=../rootM/.venv/bin/python
$V -W ignore build.py || exit 1
for m in central_vt lexington_va jackson; do $P -W ignore run.py $m || exit 1; OWNSTEP=1 $P -W ignore run.py $m || exit 1; done
$V -W ignore judge.py > judge.txt && $V -W ignore steps.py list > steps.txt && echo "all done $(date)"
