#!/usr/bin/env bash
# Stage the wireless candidate in a fresh local source tree only.
set -euo pipefail
if (( $# > 1 )) || [[ $# == 1 && $1 != --test ]]; then
    echo 'usage: bash candidates/native13/stage.sh [--test]' >&2
    exit 2
fi
: "${BE:?set BE to a clean blood-esp checkout}"
BE=$(cd "$BE" && pwd)
export BE
cd "$(dirname "$0")/../.."
root=$PWD
stage=$(bash tests/lease-fix/run.sh --stage)
[[ $stage == "$root"/.local/native12.???????? ]] || exit 1
trap 'rm -rf -- "$stage"' EXIT
cd "$stage/blood-node"
sed -i 's/0\.1\.0-native12/0.1.0-native13/g' core/commands.blood
echo '1a128386d9fb582412e821314f599a9394a8872ce60617cd5cd6b89e4dea903a  net/overlay/dhcp.blood' | sha256sum --check --status
patch -s -p0 --batch --fuzz=0 <<'DHCP13'
--- net/overlay/dhcp.blood
+++ net/overlay/dhcp.blood
@@ -562,0 +563,4 @@
+    pub request_ms: u64
+    pub select_until: u64
+    pub rebind_ms: u64
+    pub server_mac: MacAddr
@@ -576,0 +581,4 @@
+        request_ms: 0,
+        select_until: 0,
+        rebind_ms: 0,
+        server_mac: MacAddr.ZERO,
@@ -597,4 +605,8 @@
-    }
-}
-
-/// Build a DHCPv4 client request (`DHCPDISCOVER` or `DHCPREQUEST`) broadcast frame into `tx`.
+        request_ms: 0,
+        select_until: 0,
+        rebind_ms: 0,
+        server_mac: MacAddr.ZERO,
+    }
+}
+
+/// RFC 2131 Table 5: select by options; renew and rebind by ciaddr.
@@ -607,3 +619,2 @@
-    xid: u32,
-    req_ip: Ipv4Addr,
-    srv_ip: Ipv4Addr,
+    cli: DhcpClient,
+    now_ms: u64,
@@ -610,0 +622,3 @@
+    let leased = cli.lease_secs > 0
+    let unicast = leased && now_ms < cli.rebind_ms
+    let addr = if leased { cli.offered_ip } else { Ipv4Addr.ZERO }
@@ -623,3 +637,3 @@
-    write_u32_be(mut tx, base + 4, xid)
-    write_u16_be(mut tx, base + 8, 0)
-    write_u16_be(mut tx, base + 10, 0x8000u16) // Broadcast flag so router broadcasts OFFER/ACK
+    write_u32_be(mut tx, base + 4, cli.xid)
+    if !leased { write_u16_be(mut tx, base + 10, 0x8000u16) }
+    addr.write_to(mut tx, base + 12)
@@ -648 +662 @@
-    if msg_type == DHCP_MSG_REQUEST && !req_ip.is_zero() {
+    if msg_type == DHCP_MSG_REQUEST && !leased {
@@ -652 +666 @@
-        req_ip.write_to(mut tx, p + 2)
+        cli.offered_ip.write_to(mut tx, p + 2)
@@ -654 +668 @@
-        if !srv_ip.is_zero() {
+        if !cli.server_ip.is_zero() {
@@ -658 +672 @@
-            srv_ip.write_to(mut tx, p + 2)
+            cli.server_ip.write_to(mut tx, p + 2)
@@ -692 +706 @@
-        MacAddr.BROADCAST,
+        if unicast { cli.server_mac } else { MacAddr.BROADCAST },
@@ -694,2 +708,2 @@
-        Ipv4Addr.ZERO,
-        Ipv4Addr.BROADCAST,
+        addr,
+        if unicast { cli.server_ip } else { Ipv4Addr.BROADCAST },
@@ -714,0 +729,6 @@
+    // Four initial requests without an ACK: retire this offer and its XID.
+    if cli.state == DHCPC_REQUESTING && cli.lease_secs == 0 && now_ms >= cli.select_until {
+        let next = cli.xid.wrapping_add(1)
+        cli = DhcpClient.start(our_mac)
+        cli.xid = next
+    }
@@ -722,3 +742,2 @@
-            cli.xid,
-            Ipv4Addr.ZERO,
-            Ipv4Addr.ZERO,
+            cli,
+            now_ms,
@@ -731,0 +751,2 @@
+        // Measure the lease from request transmission, not reply delivery.
+        cli.request_ms = now_ms
@@ -733,0 +755,3 @@
+        if now_ms < cli.rebind_ms && cli.next_tx_ms > cli.rebind_ms {
+            cli.next_tx_ms = cli.rebind_ms
+        }
@@ -739,3 +763,2 @@
-            cli.xid,
-            cli.offered_ip,
-            cli.server_ip,
+            cli,
+            now_ms,
@@ -800 +823,3 @@
-    let lease_secs: u32 = 3600
+    let lease_secs: u32 = 0
+    let t1: u64 = 0
+    let t2: u64 = 0
@@ -829,0 +855,4 @@
+        } else if code == 58 && olen == 4 {
+            t1 = read_u32_be(rx, opt_pos + 2).to_u64() * 1000
+        } else if code == 59 && olen == 4 {
+            t2 = read_u32_be(rx, opt_pos + 2).to_u64() * 1000
@@ -839,0 +869,2 @@
+        cli.request_ms = now_ms
+        cli.select_until = now_ms + 6000
@@ -846,3 +877,2 @@
-            cli.xid,
-            yiaddr,
-            srv_id,
+            cli,
+            now_ms,
@@ -852,0 +883,3 @@
+    if cli.lease_secs == 0 || now_ms < cli.rebind_ms {
+        if srv_id != cli.server_ip { return 0 }
+    }
@@ -853,0 +887,3 @@
+        let ms = lease_secs.to_u64() * 1000
+        if now_ms < cli.request_ms || now_ms - cli.request_ms >= ms { return 0 }
+        if srv_id.is_zero() || eth.src.is_zero() || eth.src.is_multicast() { return 0 }
@@ -861,2 +897,11 @@
-        cli.bound_ms = now_ms
-        cli.next_tx_ms = now_ms + lease_secs.to_u64() * 500
+        cli.bound_ms = cli.request_ms
+        // Same-LAN next hop from the ACK. No routed/relay support.
+        cli.server_mac = eth.src
+        if t1 == 0 { t1 = ms / 2 }
+        if t2 == 0 { t2 = ms * 7 / 8 }
+        if t1 >= t2 || t2 >= ms {
+            t1 = ms / 2
+            t2 = ms * 7 / 8
+        }
+        cli.next_tx_ms = cli.bound_ms + t1
+        cli.rebind_ms = cli.bound_ms + t2
@@ -871,2 +916,3 @@
-        cli.state = DHCPC_DISCOVERING
-        cli.next_tx_ms = now_ms
+        let next = cli.xid.wrapping_add(1)
+        cli = DhcpClient.start(our_mac)
+        cli.xid = next
DHCP13
if [[ $# == 0 ]]; then
    trap - EXIT
    printf '%s\n' "$stage"
else
    net/prepare.sh "$BE/net/blood_net" "$stage/net"
    cat "$root/tests/lease-fix/lease_tests.blood" \
        "$root"/candidates/native13/{wire,recovery}_tests.blood >> "$stage/net/net_tests.blood"
    cd "$stage/net"
    TMPDIR="$stage" BLOOD_NO_VERDICT_CACHE=1 blood test --db "$stage/db" --engine native -k native13 -k native12 -k 'active open client' -k 'DHCPv4 client completes'
fi
