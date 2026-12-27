#!/usr/bin/env bash
# Offline native12 candidate: patch a pinned copy, never the release sources.
set -euo pipefail
export LC_ALL=C GIT_OPTIONAL_LOCKS=0
if (( $# > 1 )) || [[ ${1:-} != '' && $1 != --stage ]]; then
    echo "usage: bash tests/lease-fix/run.sh [--stage]" >&2
    exit 2
fi
cd "$(dirname "$0")/../.."
root=$PWD
: "${BE:?set BE to the pinned local blood-esp checkout}"
BE=$(cd "$BE" && pwd)
test "$(git -C "$BE" rev-parse HEAD)" = 39098ca5f6d9c5b92ae1b49b77b263cda110ee06
test -z "$(git -C "$BE" status --porcelain --untracked-files=no)"
cd blood-node
inputs=(workspace.blood {app,core,led,stream,ws}/*.blood net/{prepare.sh,client_tests.blood,overlay/*.blood} tools/build.sh)
pin=1f0f5ae8265fc7c1caaed61ebcf6beda349d60f03ce5cca232546565b85dc3cc
if [[ $(sha256sum "${inputs[@]}" | sha256sum) != "$pin  -" ]]; then
    echo "native10 source inventory or contents changed" >&2
    exit 1
fi

mkdir -p "$root/.local"
scratch=$(mktemp -d "$root/.local/native12.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
node=$scratch/blood-node
mkdir "$node"
cp --parents "${inputs[@]}" "$node"
cd "$node"
cp "$BE/net/blood_net/dhcp.blood" net/overlay/
echo '7f799eddcb72fcad6133cb25dbc61b9a4d24c814394663935677fc0d5036276b  net/overlay/dhcp.blood' | sha256sum --check --status
sed -i 's/0\.1\.0/0.1.0-native12/g' core/commands.blood
patch -s -p0 --batch --fuzz=0 <<'NATIVE12'
--- net/overlay/stack.blood
+++ net/overlay/stack.blood
@@ -173 +173,10 @@
-    s.dhcp_client = DhcpClient.start(s.mac)
+    let cli = DhcpClient.start(s.mac)
+    if s.dhcp_client.enabled { cli.xid = s.dhcp_client.xid.wrapping_add(1) }
+    s.dhcp_client = cli
+    s.arp = ArpTable.new()
+    s.udp.rx_count = 0
+    s.udp.tx_count = 0
+    for i in 0..MAX_CONNS {
+        tcp_reset_to_closed(mut s.conns[i], false)
+        s.pending_rsts[i].valid = false
+    }
@@ -376,0 +386 @@
+            let requesting = s.dhcp_client.state == DHCPC_REQUESTING
@@ -389,0 +400,3 @@
+            if requesting && s.dhcp_client.state == DHCPC_DISCOVERING {
+                s.enable_dhcp_client() // NAK: retire the transaction and transport state too.
+            }
@@ -444,0 +458,6 @@
+
+    // Retire the old address before any TX or dispatch, even during renewal.
+    if s.dhcp_client.enabled && !s.ip.is_zero()
+        && now_ms >= s.dhcp_client.bound_ms + s.dhcp_client.lease_secs.to_u64() * 1000 {
+        s.enable_dhcp_client()
+    }
--- net/overlay/dhcp.blood
+++ net/overlay/dhcp.blood
@@ -726,0 +727,4 @@
+    if cli.state == DHCPC_BOUND && now_ms >= cli.next_tx_ms {
+        cli.xid += 1
+        cli.state = DHCPC_REQUESTING
+    }
@@ -728 +732,2 @@
-        cli.next_tx_ms = now_ms + 1500
+        // Renewal keeps the live lease and retransmits with the same XID.
+        cli.next_tx_ms = now_ms + if cli.lease_secs > 0 { 5000 } else { 1500 }
@@ -738,15 +742,0 @@
-    }
-    if cli.state == DHCPC_BOUND && cli.lease_secs >= 120 {
-        let renew_ms = (cli.lease_secs.to_u64() / 2) * 1000
-        if now_ms >= cli.bound_ms + renew_ms && now_ms >= cli.next_tx_ms {
-            cli.next_tx_ms = now_ms + 5000
-            return build_dhcp_client_msg(
-                mut tx,
-                our_mac,
-                ip_id,
-                DHCP_MSG_REQUEST,
-                cli.xid,
-                cli.offered_ip,
-                cli.server_ip,
-            )
-        }
@@ -862 +852,2 @@
-    if msg_type == DHCP_MSG_ACK && !yiaddr.is_zero() {
+    if cli.state != DHCPC_REQUESTING { return 0 }
+    if msg_type == DHCP_MSG_ACK && yiaddr == cli.offered_ip && lease_secs > 0 {
@@ -871 +862 @@
-        cli.next_tx_ms = now_ms + 1500
+        cli.next_tx_ms = now_ms + lease_secs.to_u64() * 500
NATIVE12

if [[ ${1:-} == --stage ]]; then
    trap - EXIT
    printf '%s\n' "$scratch"
    exit 0
fi
net/prepare.sh "$BE/net/blood_net" "$scratch/net"
cat "$root/tests/lease-fix/lease_tests.blood" >> "$scratch/net/net_tests.blood"
cd "$scratch/net"
BLOOD_NO_VERDICT_CACHE=1 TMPDIR="$scratch" blood test --db "$scratch/db" --engine native \
    -k native12 -k 'active open client' -k 'DHCPv4 client completes'
