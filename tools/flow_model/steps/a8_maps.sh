# StreamCat for the other maps' segments, one request at a time, smallest map first
cd /Users/mac/Fishing/local/work.noindex/flow-model
for m in ne_ct se_pa shasta_lassen feather_yuba la s_sierra central_pa n_georgia w_nc smokies or_cascades; do for w in "$m" "${m}:area"; do /Users/mac/Fishing/.venv/bin/python -W ignore code/a2_streamcat.py $w; done; done
