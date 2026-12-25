#!/bin/zsh
# Compare the live site with the pushed copy: the home page, and each active map's pages, data and tiles (as the site
# holds them: map3d_data.js.gz and the like since 2026-11-25; until 2026-12-01 this looked only for the plain names, so
# it compared the pages alone). Prints OK / DIFFERS / NOT READ per file and the home page's HTTP status. DIFFERS is only
# said of a file that came whole: on 2026-12-25 a failing line cut 44 of 71 downloads, and each was called different while
# all were right. A file not read in 3 tries is compared by the length the site gives for it.
T=${0:a:h:h:h}; S=${0:a:h}
AREAS=($($T/.venv/bin/python $S/areas.py)) || exit 1
cd $T/publish/streams-site/docs || exit 1
one() {
  f=$1
  want=$(shasum -a 256 $f | cut -c1-16)
  tmp=$(mktemp -t check_live) || return 1
  for try in 1 2 3; do
    u="https://alexanderswann.github.io/streams/$f?nocache=$RANDOM$RANDOM"
    code=$(curl -s --compressed --max-time 300 -o $tmp -w '%{http_code}' "$u"); rc=$?
    if [[ $rc == 0 && $code == 200 ]]; then
      got=$(shasum -a 256 $tmp | cut -c1-16); rm -f $tmp
      [[ $want == $got ]] && echo "OK $f" || echo "DIFFERS $f"
      return
    fi
    [[ $rc == 0 && $code == 404 ]] && { echo "DIFFERS $f (not on the site: 404)"; rm -f $tmp; return; }
    sleep 5
  done
  rm -f $tmp
  len=$(curl -sI -H 'Accept-Encoding: identity' --max-time 60 "$u" | tr -d '\r' | awk 'tolower($1) == "content-length:" {print $2}')
  if [[ -n $len && $len != $(wc -c < $f | tr -d ' ') ]]; then echo "DIFFERS $f (length $len on the site)"
  else echo "NOT READ $f (curl $rc, HTTP $code; $( [[ -n $len ]] && echo "its length is right" || echo "no answer at all" ))"; fi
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
