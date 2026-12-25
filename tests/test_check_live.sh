#!/bin/zsh
# tools/overview/check_live_all.sh: a download that breaks off is NOT READ, never DIFFERS (2026-12-25). curl is a stand-in.
T=${0:a:h:h}; D=$(mktemp -d -t check_live_test) || exit 1; trap 'rm -rf $D' EXIT
mkdir -p $D/tools/overview $D/publish/streams-site/docs/x $D/.venv/bin $D/bin
cp $T/tools/overview/check_live_all.sh $D/tools/overview/
print '#!/bin/zsh\necho x' > $D/.venv/bin/python; print '#!/bin/zsh\n:' > $D/bin/sleep
cd $D/publish/streams-site/docs; echo home > index.html; echo same > x/stream_map.html; echo new > x/stream_map_3d.html
echo long > x/map.pmtiles; echo cut > x/export_data.json.gz; echo gone > x/map3d_data.js.gz
cat > $D/bin/curl <<'C'
#!/bin/zsh
out=""; for ((i=1;i<=$#;i++)); do [[ ${@[i]} == -o ]] && out=${@[i+1]}; done
u=$@[-1]; f=${${u#*/streams/}%%\?*}; R=PUB
if [[ "$*" == *"-sI "* ]]; then case $f in x/export*) print "HTTP/2 200\r\ncontent-length: 4\r";; x/map.pm*) print "HTTP/2 200\r\ncontent-length: 99\r";; esac; exit 0; fi
case $f in
  index.html|x/stream_map.html) cat $R/$f > $out; print -n 200 ;;
  x/stream_map_3d.html) echo old > $out; print -n 200 ;;
  x/map3d_data.js.gz) echo no > $out; print -n 404 ;;
  *) echo lo > $out; print -n 200; exit 28 ;;
esac
C
sed -i.b "s|PUB|$D/publish/streams-site/docs|" $D/bin/curl; chmod +x $D/bin/* $D/.venv/bin/python
got=$(PATH=$D/bin:$PATH zsh $D/tools/overview/check_live_all.sh 2>&1)
for want in "OK index.html" "OK x/stream_map.html" "DIFFERS x/stream_map_3d.html" "DIFFERS x/map3d_data.js.gz (not on the site: 404)" \
            "DIFFERS x/map.pmtiles (length 99 on the site)" "NOT READ x/export_data.json.gz (curl 28, HTTP 200; its length is right)"; do
  print -r -- "$got" | grep -qxF -- "$want" || { echo "FAIL: no line '$want' in:"; print -r -- "$got"; exit 1; }
done
echo "test_check_live: ok"
