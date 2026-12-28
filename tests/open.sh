#!/bin/bash
# Opens BiByCam.sh on a virtual screen, as a user would, and checks that its window appears.
set -e
python3 --version
export DISPLAY=:77
Xvfb :77 -screen 0 1400x900x24 >/dev/null 2>&1 &
sleep 2
sh ./BiByCam.sh > app.log 2>&1 &
app=$!
for _ in $(seq 240); do
  if xdotool search --name '^BiByCam [0-9]' >/dev/null 2>&1; then
    sleep 4
    import -window root open.png || true
    kill -0 "$app"
    pkill -f scripts/bibycam.py
    grep -v "^\(Collecting\|Downloading\|  *Downloading\)" app.log | tail -20
    echo "the window opened"
    exit 0
  fi
  kill -0 "$app" 2>/dev/null || break
  sleep 1
done
cat app.log
echo "the window did not open"
exit 1
