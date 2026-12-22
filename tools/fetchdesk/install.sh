#!/bin/zsh
# Install the fetch desk's watcher as a LaunchAgent (runs watch.py when ~/Downloads or ~/fishing-inbox changes, and every
# 10 minutes). Persistent config on this Mac: run it yourself, or tell Claude to. Undo with uninstall.sh.
HERE=${0:a:h}; LABEL=com.alexanderswann.fetchdesk
PY=${FD_PYTHON:-/usr/bin/python3}; PLIST=$HOME/Library/LaunchAgents/$LABEL.plist
mkdir -p $HOME/Library/LaunchAgents $HOME/fishing-inbox/.fetchdesk
sed -e "s|__PY__|$PY|g" -e "s|__DIR__|$HERE|g" -e "s|__HOME__|$HOME|g" $HERE/$LABEL.plist.template > $PLIST
launchctl bootout gui/$UID $PLIST 2>/dev/null
launchctl bootstrap gui/$UID $PLIST && echo "installed: $PLIST (log: ~/fishing-inbox/.fetchdesk/watch.log)"
