#!/usr/bin/env bash
# Simulate N distinct users hitting nginx and count which color/version served each.
#   ./scripts/traffic.sh 200
set -euo pipefail
N=${1:-100}
URL=${URL:-http://localhost:8080/version}

for i in $(seq 1 "$N"); do
  curl -s -H "X-User-Id: user-$i" "$URL"
  echo
done | sort | uniq -c
