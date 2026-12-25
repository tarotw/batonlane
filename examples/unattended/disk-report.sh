#!/bin/sh
# The work of one ticket, for a runner with BATONLANE_AGENT=command. The runner has already taken the ticket
# and starts this in an empty folder. ticket.json there holds the ticket and its case.
client="$HOME/.agents/skills/batonlane-tickets/scripts/batonlane.py"

if df -h > disk.txt; then
  python3 "$client" attach disk.txt &&
    python3 "$client" done --summary "Measured. The numbers are in disk.txt."
else
  python3 "$client" fail "df did not work on this machine"
fi
