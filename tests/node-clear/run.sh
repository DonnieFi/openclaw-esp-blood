#!/usr/bin/env bash
# Offline native11 candidate. Patch a fresh copy only; never update blood-node/.
set -euo pipefail
export LC_ALL=C
if (( $# > 1 )) || [[ ${1:-} != '' && $1 != --stage ]]; then
    echo "usage: bash tests/node-clear/run.sh [--stage]" >&2
    exit 2
fi
cd "$(dirname "$0")/../.."
root=$PWD
cd blood-node
inputs=(workspace.blood {app,core,led,stream,ws}/*.blood net/{prepare.sh,client_tests.blood,overlay/*.blood} tools/build.sh)
pin=1f0f5ae8265fc7c1caaed61ebcf6beda349d60f03ce5cca232546565b85dc3cc
if [[ $(sha256sum "${inputs[@]}" | sha256sum) != "$pin  -" ]]; then
    echo "native10 source inventory or contents changed" >&2
    exit 1
fi
mkdir -p "$root/.local"
scratch=$(mktemp -d "$root/.local/native11.XXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
node=$scratch/blood-node
mkdir "$node"
if [[ ${1:-} == --stage ]]; then
    cp --parents "${inputs[@]}" "$node"
else
    cp --parents {core,ws}/*.blood "$node"
    printf 'Workspace { members: ["core", "ws"] }\n' > "$node/workspace.blood"
fi
cp "$root/tests/node-clear/clear_tests.blood" "$node/core/"
cd "$node"
patch -s -p0 --batch --fuzz=0 <<'NATIVE11'
--- core/pattern.blood
+++ core/pattern.blood
@@ -24,0 +25,2 @@
+    pub clearFailures: u8
+    pub outputKnown: bool
@@ -37 +39 @@
-        source:0, edge:0, raw:false, stable:false, armed:false,
+        clearFailures:0, outputKnown:false, source:0, edge:0, raw:false, stable:false, armed:false,
@@ -50 +51,0 @@
-    p.clear = false
@@ -54,0 +56,3 @@
+pub fn Player.busy(p: Player) -> bool { p.active || p.clear }
+pub fn Player.clearFault(p: Player) -> bool { p.clearFailures >= 3 }
+
@@ -56 +60 @@
-    if p.active { return false }
+    if p.busy() { return false }
@@ -113 +117 @@
-    if p.active || repeat < 1 || repeat > 12 || data.len()==0 || data.len()>384 || data.len()%16 != 0 { return false }
+    if p.busy() || repeat < 1 || repeat > 12 || data.len()==0 || data.len()>384 || data.len()%16 != 0 { return false }
@@ -138,2 +142,2 @@
-pub fn Player.stop(mut p: Player) {
-    p.total = 0
+// left/right are driver arguments. A request is not an acknowledgement.
+priv fn Player.requestClear(mut p: Player) {
@@ -141,0 +146,10 @@
+    p.outputKnown = false
+    p.left = 0
+    p.right = 0
+}
+
+pub fn Player.stop(mut p: Player) {
+    p.total = 0
+    p.requestClear()
+    // Only a fresh stop after exhaustion can rearm the retry budget.
+    if p.clearFault() { p.clearFailures = 0 }
@@ -147,3 +161 @@
-        p.clear = false
-        p.left = 0
-        p.right = 0
+        if p.clearFault() { return 0 }
@@ -156,3 +168 @@
-        p.active = false
-        p.left = 0
-        p.right = 0
+        p.requestClear()
@@ -169 +179 @@
-// Count completed patterns only after the driver's final off transaction succeeds.
+// display calls pair then ack synchronously for every nonzero tick.
@@ -170,0 +181,2 @@
+    if code==2 && (!p.clear || p.clearFault()) { return }
+    p.outputKnown = ok
@@ -173,6 +185,7 @@
-        p.active = false
-        p.clear = code == 1
-        p.total = 0
-    } else if code == 1 { p.frames += 1 }
-    else if code == 2 && p.total > 0 && p.fired == p.total {
-        p.completed += 1
+        if code==1 { p.stop() }
+        else { p.clearFailures += 1 }
+    } else if code==1 { p.frames += 1 }
+    else if code==2 {
+        p.clear = false
+        p.clearFailures = 0
+        if p.total>0 && p.fired==p.total { p.completed += 1 }
--- core/commands.blood
+++ core/commands.blood
@@ -51 +51 @@
-    w.text(b"{\"firmware\":\"blue-eyes-blood/0.1.0\",\"uptimeMs\":")
+    w.text(b"{\"firmware\":\"blue-eyes-blood/0.1.0-native11\",\"uptimeMs\":")
@@ -77,2 +77,10 @@
-    w.metric("left",p.left.to_u64())
-    w.metric("right",p.right.to_u64())
+    w.text(b",\"clearPending\":")
+    w.truth(p.clear)
+    w.text(b",\"clearFault\":")
+    w.truth(p.clearFault())
+    w.text(b",\"physicalState\":\"unknown\",\"outputKnown\":")
+    w.truth(p.outputKnown)
+    if p.outputKnown {
+        w.metric("left",p.left.to_u64())
+        w.metric("right",p.right.to_u64())
+    } else { w.text(b",\"left\":null,\"right\":null") }
@@ -90 +98 @@
-    if p.active { return 2 }
+    if p.busy() { return 2 }
@@ -110 +118 @@
-        out.text(b"\"systemName\":\"blood-esp\",\"systemVersion\":\"39098ca5\",\"appVersion\":\"0.1.0\",\"applicationLanguage\":\"Blood\",\"board\":\"Reil Industrial Blue Eyes\"}")
+        out.text(b"\"systemName\":\"blood-esp\",\"systemVersion\":\"39098ca5\",\"appVersion\":\"0.1.0-native11\",\"applicationLanguage\":\"Blood\",\"board\":\"Reil Industrial Blue Eyes\"}")
NATIVE11

if [[ ${1:-} == --stage ]]; then
    trap - EXIT
    printf '%s\n' "$scratch"
    exit 0
fi
export TMPDIR="$scratch" BLOOD_NO_VERDICT_CACHE=1
blood test core --db "$scratch/db" --engine native -k native11 \
    -k 'callsign six' -k 'custom bounded' -k 'command, duplicate guard' -k 'custom chat timeline'
