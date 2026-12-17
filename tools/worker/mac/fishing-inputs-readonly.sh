#!/bin/zsh
# Forced command for the laptop's SECOND key on the Mac, "fishing-laptop-inputs" (2026-12-16; the first key,
# "fishing-laptop-worker", stays as it is: rsync into the inbox only). This key may only READ: an rsync server that
# sends (--sender) files from a few folders (READ below: the project's data/raw, the user-fetched files, and the
# drive's downloads folder of saved stored-layer files) to the laptop, for tools/worker/sync_inputs.sh. Nothing on the Mac is
# written, deleted or run besides that rsync, and only one line per request goes to the inbox's .access.log.
# The user installs it (it is not installed by any script):
#   cp tools/worker/mac/fishing-inputs-readonly.sh /Users/mac/bin/ && chmod 755 /Users/mac/bin/fishing-inputs-readonly.sh
#   and one line in ~/.ssh/authorized_keys (README.md, "Inputs from the Mac"):
#   restrict,command="/Users/mac/bin/fishing-inputs-readonly.sh" ssh-ed25519 AAAA... fishing-laptop-inputs
# Accepted, exactly: rsync --server --sender -<flags> . <path> [<path> ...]
#   flags: only l r t c n R v o g p (no -L/-k/-K: links are sent as links, never followed out of the folders; no long
#          options at all: no --remove-source-files, no --files-from, no filter files)
#   paths: absolute, inside READ below, no "..", no wildcards, no symbolic link anywhere on the way (the path is its own
#          real path), and there
# Anything else is refused and logged.
INBOX=/Users/mac/fishing-inbox
LOG=$INBOX/.access.log
READ=(/Users/mac/Fishing/data/raw /Users/mac/fishing-inbox/user-fetched /Volumes/Extreme/Claude/Fishing/downloads
      ${=FISHING_INPUTS_EXTRA_READ:-})
cmd=${SSH_ORIGINAL_COMMAND:-}
print -r -- "$(date '+%F %T') inputs: $cmd" >> $LOG 2>/dev/null
refuse() { print -r -- "refused ($1)" >> $LOG 2>/dev/null; echo "refused: $1 (this key may only read the build inputs)" >&2; exit 1; }
[[ $cmd == *[\;\&\|\`\$\<\>\(\)\{\}\*\?\[\]\~\\\'\"]* || $cmd == *$'\n'* ]] && refuse "a character no rsync request needs"
w=(${=cmd})
(( ${#w} >= 6 )) || refuse "not an rsync read"
[[ ${w[1]} == rsync && ${w[2]} == --server && ${w[3]} == --sender ]] || refuse "not rsync --server --sender"
[[ ${w[4]} =~ '^-[lrtcnRvogp]+$' ]] || refuse "flags other than -lrtcnRvogp"
[[ ${w[5]} == . ]] || refuse "options after the flags"
for p in ${w[6,-1]}; do
  [[ $p == /* && /$p/ != */../* && /$p/ != */./* ]] || refuse "a path that is not plain and absolute: $p"
  q=${p%/}
  [[ -e $q ]] || refuse "not there: $p"
  [[ ${q:A} == $q ]] || refuse "a symbolic link on the way: $p"
  ok=0
  for r in $READ; do [[ $q == $r || $q == $r/* ]] && ok=1; done
  (( ok )) || refuse "outside the folders this key may read: $p"
done
exec /usr/bin/rsync --server --sender ${w[4]} . ${w[6,-1]}
