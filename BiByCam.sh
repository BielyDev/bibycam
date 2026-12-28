#!/bin/sh
# Opens BiByCam on Linux. The first time, or when requirements.txt changes, it prepares the libraries.
folder=$(dirname "$(readlink -f "$0")")
venv="${XDG_DATA_HOME:-$HOME/.local/share}/bibycam"
python="$venv/bin/python"

fail() {
  echo "$1" >&2
  if command -v notify-send >/dev/null 2>&1; then notify-send BiByCam "$1"; fi
  exit 1
}

if ! cmp -s "$folder/requirements.txt" "$venv/installed.txt" || ! "$python" -c "" 2>/dev/null; then
  python3 -c "import sys; sys.exit(sys.version_info < (3, 12))" 2>/dev/null ||
    fail "BiByCam needs Python 3.12 or newer."
  echo "Preparing the libraries, please wait..."
  python3 -m venv --clear "$venv" ||
    fail "Could not prepare Python. On Debian and Ubuntu, install the python3-venv package."
  "$python" -m pip install --disable-pip-version-check --only-binary=:all: -r "$folder/requirements.txt" ||
    fail "Could not download the libraries. Open BiByCam.sh in a terminal to see why."
  cp "$folder/requirements.txt" "$venv/installed.txt"
fi
"$python" "$folder/scripts/bibycam.py"
status=$?
case $status in
  0 | 130 | 143) exit $status ;;  # closed normally or by the system
esac
fail "BiByCam closed with an error. A system library may be missing: see the Linux part of the README, or open BiByCam.sh in a terminal."
