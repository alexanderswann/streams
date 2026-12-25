#!/bin/zsh
# Compare the live site with the pushed copy: the home page, and each active map's pages, data and tiles (as the site
# holds them: map3d_data.js.gz and the like since 2026-11-25; until 2026-12-01 this looked only for the plain names, so
# it compared the pages alone). Prints OK / DIFFERS per file and the home page's HTTP status.
T=${0:a:h:h:h}; S=${0:a:h}
AREAS=($($T/.venv/bin/python $S/areas.py)) || exit 1
cd $T/publish/streams-site/docs || exit 1
one() {
  f=$1
  want=$(shasum -a 256 $f | cut -c1-16)
  got=$(curl -s --compressed --max-time 300 "https://alexanderswann.github.io/streams/$f?nocache=$RANDOM$RANDOM" | shasum -a 256 | cut -c1-16)
  [[ $want == $got ]] && echo "OK $f" || echo "DIFFERS $f"
}
files=(index.html)
for a in $AREAS; do
  for f in stream_map.html stream_map_3d.html map3d_data.js map3d_data.js.gz export_data.json.gz map.pmtiles; do [[ -f $a/$f ]] && files+=($a/$f); done
done
for f in $files; do one $f &
  while (( $(jobs -r | wc -l) >= 5 )); do sleep 0.3; done
done
wait
echo "home page: $(curl -s -o /dev/null -w '%{http_code}' --max-time 30 https://alexanderswann.github.io/)"
