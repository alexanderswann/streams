#!/bin/zsh
# Remove the fetch desk's LaunchAgent. Files already filed stay where they are.
LABEL=com.alexanderswann.fetchdesk; PLIST=$HOME/Library/LaunchAgents/$LABEL.plist
launchctl bootout gui/$UID $PLIST 2>/dev/null; rm -f $PLIST && echo "removed $PLIST"
