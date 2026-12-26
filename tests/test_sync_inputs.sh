#!/bin/zsh
# tools/worker/sync_inputs.sh against a made-up Mac (a folder read through the real forced command of the read-only key):
# a copy makes the ordinary entries equal and keeps what it replaces, and a copy-only history is only added to: the
# laptop's own files are never replaced, removed or moved, also when the Mac has no such folder (2026-12-25).
#   zsh tests/test_sync_inputs.sh
set -u
P=${0:a:h:h}
T=$(mktemp -d /tmp/sync_inputs_test.XXXXXX) || exit 1
T=${T:A}                                       # /private/tmp on the Mac: the forced command takes real paths only
trap 'rm -rf $T' EXIT
fail() { print -r -- "test_sync_inputs: FAILED: $1"; [[ -n ${2:-} ]] && print -r -- "$2"; exit 1; }
H=$T/home; L=$H/Fishing; M=$T/mac
mkdir -p $H $L/tools/worker $L/scripts $M/data/raw/_national/plain $M/data/raw/ne_ct/_shared/netcache $M/data/raw/ne_ct/empty \
         $L/data/raw/_national/{plain,history} $L/data/raw/ne_ct/_shared/netcache
cp $P/tools/worker/{sync_inputs.sh,inputs.py} $L/tools/worker/ && cp $P/scripts/oscompat.sh $L/scripts/ && ln -s $P/.venv $L/.venv || fail setup
cat > $L/tools/worker/inputs.txt <<'L'
project  data/raw/_national/plain/
project  data/raw/_national/history/     copy-only
project  data/raw/{area}/_shared/netcache/     only=*-weekly-stocking-*  copy-only
project  data/raw/{area}/empty/
drive    a_file_of_the_drive.gpkg
L
print mac > $M/data/raw/_national/plain/a; print mac-new > $M/data/raw/_national/plain/b
print here-old > $L/data/raw/_national/plain/b; print here-only > $L/data/raw/_national/plain/c
print season > $L/data/raw/_national/history/ma.csv                                  # the Mac has no history/ at all
N=_shared/netcache
print mac > $M/data/raw/ne_ct/$N/ct-weekly-stocking-1.json; print mac > $M/data/raw/ne_ct/$N/ct-weekly-stocking-2.json
print here > $L/data/raw/ne_ct/$N/ct-weekly-stocking-2.json; print here > $L/data/raw/ne_ct/$N/ct-weekly-stocking-3.json
print here > $L/data/raw/ne_ct/$N/other.json
# the "ssh": what follows the host is the Mac's command. The laptop's GNU rsync asks "rsync --server --sender -nlrc . <path>";
# the Mac's own openrsync, when this test runs there, spells the same request out, so it is put into GNU's form first
cat > $T/ssh.zsh <<X
#!/bin/zsh
while [[ \$1 != rsync ]]; do shift; done
w=("\$@")
if [[ \${w[4]} == --* || \${w[5]} == -* ]]; then
  f=""; for x in \${w[4,-1]}; do [[ \$x == . ]] && break; [[ \$x == --* ]] || f+=\${x#-}; done
  w=(rsync --server --sender -\$f . \${w[-1]})
fi
SSH_ORIGINAL_COMMAND="\$w" FISHING_INPUTS_EXTRA_READ=$M exec zsh $T/forced.sh
X
sed -e "s#^INBOX=.*#INBOX=$T#" $P/tools/worker/mac/fishing-inputs-readonly.sh > $T/forced.sh      # its log goes here
run() { HOME=$H INPUTS_MAC_PROJECT=$M INPUTS_HERE_PROJECT=$L INPUTS_HERE_INBOX=$H/fishing-inbox INPUTS_HERE_DRIVE=$H/stored SYNC_SSH="zsh $T/ssh.zsh" MIN_FREE_GB=1 zsh $L/tools/worker/sync_inputs.sh "$@" 2>&1; }

out=$(run verify mac@test ne_ct); rc=$?
(( rc == 1 )) || fail "a verify with differences must exit 1 (got $rc)" "$out"
[[ $out == *"DIFFERS project/data/raw/_national/plain/: 3 file(s)"* ]] || fail "plain/ should differ by 3 files" "$out"
[[ $out == *"note: project/data/raw/_national/history/: here, not on the Mac"* ]] || fail "a history only here is a note" "$out"
[[ $out == *"DIFFERS project/data/raw/ne_ct/empty"* ]] && fail "an empty folder is no difference" "$out"
[[ $(cat $L/data/raw/_national/plain/b) == here-old ]] || fail "verify copied something" "$out"

out=$(run mac@test ne_ct); rc=$?
(( rc == 0 )) || fail "the copy should end verified (got $rc)" "$out"
[[ $(cat $L/data/raw/_national/plain/{a,b}) == $'mac\nmac-new' && ! -e $L/data/raw/_national/plain/c ]] || fail "plain/ is not the Mac's" "$out"
[[ $(cat $H/fishing-inputs-old/*/project/data/raw/_national/plain/{b,c}) == $'here-old\nhere-only' ]] || fail "what was replaced is not kept" "$out"
[[ $(cat $L/data/raw/_national/history/ma.csv 2>/dev/null) == season ]] || fail "the history only here was moved or removed" "$out"
[[ $(cat $L/data/raw/ne_ct/$N/*-weekly-stocking-{1,2,3}.json) == $'mac\nhere\nhere' ]] || fail "a weekly file here was replaced or removed" "$out"
[[ $(cat $L/data/raw/ne_ct/$N/other.json) == here ]] || fail "a file outside only= was touched" "$out"
[[ $(cat $M/data/raw/_national/plain/a) == mac && ! -e $M/data/raw/_national/history ]] || fail "the Mac's side changed" "$out"
# a file of the Mac's external drive, which no login over the network may read, is left out and stops nothing (2026-12-26:
# it stopped the copy of 47 fetched files and three builds); SYNC_DRIVE=1 asks for it, and its refusal is said
[[ $out == *"left out: 1 file(s) of the Mac's external drive"* ]] || fail "the drive's file should be left out, and said so" "$out"
out=$(SYNC_DRIVE=1 run verify mac@test ne_ct); [[ $out == *"left out"* ]] && fail "SYNC_DRIVE=1 asks for the drive's files" "$out"
# the script run from elsewhere for this checkout
cp $L/tools/worker/sync_inputs.sh $T/elsewhere.sh
out=$(HOME=$H INPUTS_MAC_PROJECT=$M INPUTS_HERE_PROJECT=$L INPUTS_HERE_INBOX=$H/fishing-inbox INPUTS_HERE_DRIVE=$H/stored SYNC_ROOT=$L zsh $T/elsewhere.sh list ne_ct); [[ $out == *"$L/data/raw/_national/plain/"* ]] || fail "SYNC_ROOT is not used" "$out"
out=$(HOME=$H SYNC_ROOT=$L zsh $T/elsewhere.sh list ne_ct)      # and its "here" is that checkout, not ~/Fishing
[[ $(print -r -- "$out" | cut -f2) == *"$L/data/raw/_national/plain/"* ]] || fail "the inputs would go to another checkout" "$out"
print "test_sync_inputs: OK"
