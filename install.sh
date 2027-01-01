#!/usr/bin/env bash
# Puts the flight board on a fresh Raspberry Pi OS. Sign in to the Pi, then run this from the folder:   ./install.sh
# or, once a version is published, without downloading anything first:
#   curl -fsSL https://github.com/Onggiverse/FlightBoard/releases/latest/download/install.sh | bash
#
# Already have a receiver? The installer asks for its address, so this Pi needs no radio. Or give it in advance:
#   curl -fsSL .../install.sh | FLIGHT_BOARD_FEEDER=192.168.1.50 bash
#
# It asks only for what is missing: the Wi-Fi only if there is no internet, and a name only if the Pi has the standard one.
# Your location and time zone come from your phone afterward. Run it again at any time; your settings and logbook stay.
set -euo pipefail
FROM=${FLIGHT_BOARD_FROM:-https://github.com/Onggiverse/FlightBoard/releases/latest/download}

main() {
  [ "$(uname -s)" = Linux ] && command -v apt-get >/dev/null && command -v systemctl >/dev/null ||
    { echo "This needs Raspberry Pi OS."; exit 1; }
  [ "$(uname -m)" != armv6l ] ||
    { echo "This Pi's processor is too old for the flight board. Use a Pi Zero 2 W, or a Pi 2 or newer. Nothing was changed."; exit 1; }
  local HERE WORK=
  HERE=$(cd "$(dirname "${BASH_SOURCE[0]:-.}")" 2>/dev/null && pwd || pwd)
  if [ ! -f "$HERE/card/setup.sh" ]; then   # started with curl, so fetch the rest
    WORK=$(mktemp -d); trap "rm -rf '$WORK'" EXIT
    echo "Downloading the newest flight board"
    curl -fsSL -o "$WORK/latest.json" "$FROM/latest.json" || { echo "No published version was found at $FROM"; exit 1; }
    local VERSION SUM
    read -r VERSION SUM < <(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["version"], d["sha256"])' "$WORK/latest.json")
    [[ "$VERSION" =~ ^[0-9.]+$ ]] || { echo "The version could not be read."; exit 1; }
    curl -fSL --progress-bar -o "$WORK/board.tar.gz" "$FROM/flight-board-$VERSION.tar.gz"
    echo "$SUM  $WORK/board.tar.gz" | sha256sum -c --quiet || { echo "The download was damaged. Run this again."; exit 1; }
    mkdir "$WORK/board"; tar -xzf "$WORK/board.tar.gz" -C "$WORK/board"
    HERE=$WORK/board
  fi
  # The questions are read from the keyboard even when this script itself comes from curl.
  if [ "$(id -u)" -eq 0 ]; then bash "$HERE/card/install.sh"; else echo "Your Pi password may be needed."; sudo FLIGHT_BOARD_FEEDER="${FLIGHT_BOARD_FEEDER:-}" bash "$HERE/card/install.sh"; fi
}
main "$@"
