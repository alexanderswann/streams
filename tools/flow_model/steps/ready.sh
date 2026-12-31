# no heavy work from 9:50 pm to 7 am Pacific time
h=$(TZ=America/Los_Angeles date +%H%M); if [ "$h" -ge 2145 ] || [ "$h" -lt 0700 ]; then echo "night: not started"; exit 1; fi
zsh code/today3.sh rehearse; zsh code/today3.sh closed; echo ready
