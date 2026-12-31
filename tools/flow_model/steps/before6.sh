# what the sixth version's last step needs, kept apart (clones, read only): each map's table before mine, the page to be replaced and its build
cd /Users/mac/Fishing/local/work.noindex/flow-model || exit 1; setopt null_glob; L=/Users/mac/Fishing/local; chmod -R u+w raw/before6 2>/dev/null; rm -rf raw/before6
for m in jackson lexington_va central_vt; do
  if [ $m = central_vt ]; then T=out/page_before; B=$L/work.noindex/live-score-gaps/root_central_vt/output/central_vt; else T=$L/test5-$m/data/today; B=$L/test5-$m/output/$m; fi
  mkdir -p raw/before6/$m/table raw/before6/$m/page; cp -c $T/${m}_flow.csv.gz.b64 $T/${m}_flow.json raw/before6/$m/table/
  for f in stream_map.html map3d_data.js today_data.js stream_reaches_ranked.csv streams_drawn.gpkg; do cp -c $B/$f raw/before6/$m/page/; done
  for d in $B/*/flow_streams.csv; do r=${d:h:t}; mkdir -p raw/before6/$m/page/$r; cp -c $d raw/before6/$m/page/$r/; done; done
cp "/Users/mac/Library/Application Support/Claude/side-session-notes/local_e3cdfffb-0b65-41f5-9ffa-1ded44d9d362/live-score-gaps/dams-page-against-flow-model.csv" raw/before6/dams.csv; chmod -R a-w raw/before6; ls raw/before6/*/page | tr '\n' ' '; du -sh raw/before6
