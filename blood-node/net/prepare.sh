#!/bin/sh
set -eu
[ "$#" -eq 2 ] || { echo "usage: $0 PUBLIC_BLOOD_NET FRESH_OUTPUT_DIR" >&2; exit 2; }
src=$1; out=$2
[ -d "$src" ] || { echo 'source directory missing' >&2; exit 1; }
[ ! -e "$out" ] || { echo 'output must not already exist' >&2; exit 1; }
mkdir -p "$out"
for f in checksum.blood dhcp.blood eth_arp.blood icmp.blood net_tests.blood package.blood README.md stack.blood tcp.blood types.blood udp.blood; do cp "$src/$f" "$out/$f"; done
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cp "$here"/overlay/*.blood "$out/"

cat "$here/client_tests.blood" >> "$out/net_tests.blood"
