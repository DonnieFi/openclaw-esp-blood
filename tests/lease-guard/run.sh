#!/usr/bin/env bash
# Baseline only. No device, network or local settings are needed.
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${BE:?set BE to the pinned local blood-esp checkout}"
test "$(git -C "$BE" rev-parse HEAD)" = 39098ca5f6d9c5b92ae1b49b77b263cda110ee06
test -z "$(git -C "$BE" status --porcelain --untracked-files=no)"
test "$(sha256sum < "$BE/net/blood_net/dhcp.blood")" = '7f799eddcb72fcad6133cb25dbc61b9a4d24c814394663935677fc0d5036276b  -'
mkdir -p .local
out=$(mktemp -d "$PWD/.local/lease.XXXXXXXX")
blood-node/net/prepare.sh "$BE/net/blood_net" "$out/net"
cat tests/lease-guard/lease_tests.blood >> "$out/net/net_tests.blood"
cd "$out/net"
BLOOD_NO_VERDICT_CACHE=1 blood test --engine native -k 'native10 lease characterization'
