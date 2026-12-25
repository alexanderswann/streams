# Was it the network? For the drivers' one retry of a download step (2026-12-01). A step that downloads used to be run
# once more after NET_PAUSE s whatever stopped it, so a refusal that can only repeat (00_area.py's "the outline needs
# a box of 35,136 km2 ... split it into ranges") waited two minutes and failed again, looking stalled. Now it is run
# again only when the end of its own output shows a network failure: netfetch.py's NetworkDown, FetchError,
# HardTimeout, RateLimited and NET_FAIL, or the requests, urllib3, socket, SSL and curl/GDAL HTTP errors under them.
# A step that gives up on a server after its own tries says so with netfetch.FetchError ("no usable answer", 2026-12-02:
# s_sierra's 02e_access stopped on a USFS outage that a retry would have outlasted).
#   source ./netretry.sh            in a driver (run_base.sh, run_mid.sh, run_late.sh, run_rebuild_a.sh, run_refresh_late.sh)
#   n0=$(wc -l < $LOG)              before the step runs, after its "== ..." line
#   net_failed $LOG $n0             true when the step's last 40 lines show a network failure
#   why_failed $LOG $n0 $rc         the step's last line of output, for the "  why:" line under FAILED
NET_FAIL_RE='NetworkDown|FetchError|HardTimeout|RateLimited|NET_FAIL|requests\.exceptions|ConnectionError|ConnectTimeout|ReadTimeout|Timeout|urllib3|RemoteDisconnected|ChunkedEncodingError|IncompleteRead|ProtocolError|SSLError|socket\.(timeout|gaierror)|Temporary failure in name resolution|Name or service not known|nodename nor servname|Connection (reset|refused|aborted)|[Tt]imed out|not complete within|Overpass failed|no usable answer|HTTP ?(Error )?5[0-9][0-9]|HTTP response code: ?(429|5)|CPLE_Http|[Cc]url error'

net_failed() {   # net_failed <log> <its line count before the step>
  tail -n +$(( ${2:-0} + 1 )) $1 2>/dev/null | tail -n 40 | grep -Eq -- "$NET_FAIL_RE"
}

why_failed() {   # why_failed <log> <its line count before the step> [<its exit code>]: the step's last line of output, and
                 # first, for a code over 128, the signal that ended it: a step that is killed or crashes says nothing
                 # itself (2026-12-24: 11g_stored died on central_vt and "why" named the last layer it had read)
  (( ${3:-0} > 128 )) && echo -n "killed or crashed (signal $(( $3 - 128 )), SIG$(kill -l $(( $3 - 128 )) 2>/dev/null)); last line: "
  tail -n +$(( ${2:-0} + 1 )) $1 2>/dev/null | grep -v -e '^[[:space:]]*$' -e '^FAILED ' | tail -1 | cut -c1-240
}
