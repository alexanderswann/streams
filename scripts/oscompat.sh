# The few commands that differ between macOS (this Mac) and Linux (the Windows laptop's WSL2 Ubuntu, the second build
# machine: tools/worker/README.md), for the drivers and tools that use them (2026-12-01). On macOS each one is exactly
# the command those scripts ran before, so nothing changes on the Mac; on Linux it is the GNU equivalent.
#   source ${0:a:h}/oscompat.sh      (or the project's scripts/oscompat.sh, from tools/ and audit/scripts/)
#   os_cwd <pid>                    a process's working folder (lsof's cwd; /proc/<pid>/cwd)
#   os_md5 <file>                   a file's md5, the hex digits only (md5 -q; md5sum)
#   os_date_at <epoch> [+format]    a time given in seconds since 1970 (date -r; date -d @)
#   os_cp_clone <cp args>           cp, as copy-on-write clones where the disk can (cp -c on APFS; cp --reflink=auto)
#   os_dev <path>                   the device a path is on (stat -f %d; stat -c %d)
#   os_mktemp_d <name>              a new temporary folder <name>.XXXXXXXX in $TMPDIR (mktemp -d -t on both)
#   os_bg <command ...>             a command at background priority (taskpolicy -b nice -n 15; nice -n 15 ionice -c 3)
#   FISHING_ROOT                    the project's main folder: /Users/mac/Fishing on the Mac, ~/Fishing on a worker
#                                   (the environment's value wins: tools/worker/setup_worker.sh sets it when the clone
#                                   is elsewhere)
#   OS_TMP                          the machine-wide temporary folder (/private/tmp; /tmp)
if [[ $OSTYPE == darwin* ]]; then
  FISHING_ROOT=${FISHING_ROOT:-/Users/mac/Fishing}
  OS_TMP=/private/tmp
  os_cwd() { lsof -a -p $1 -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' }
  os_md5() { md5 -q "$1" }
  os_date_at() { date -r $1 "${@:2}" }
  os_cp_clone() { cp -c "$@" }
  os_dev() { stat -f %d "$1" }
  os_mktemp_d() { mktemp -d -t $1 }
  os_bg() { taskpolicy -b nice -n 15 "$@" }
else
  FISHING_ROOT=${FISHING_ROOT:-$HOME/Fishing}
  OS_TMP=/tmp
  os_cwd() { readlink /proc/$1/cwd 2>/dev/null }
  os_md5() { md5sum < "$1" | cut -c1-32 }
  os_date_at() { date -d @$1 "${@:2}" }
  os_cp_clone() { cp --reflink=auto "$@" }
  os_dev() { stat -c %d "$1" }
  os_mktemp_d() { mktemp -d -t $1.XXXXXXXX }
  os_bg() { if command -v ionice > /dev/null; then nice -n 15 ionice -c 3 "$@"; else nice -n 15 "$@"; fi }
fi
