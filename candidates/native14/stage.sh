#!/usr/bin/env bash
# Build a fresh source workspace; keep both parent candidates reproducible.
set -euo pipefail
if (( $# )); then echo 'usage: bash candidates/native14/stage.sh' >&2; exit 2; fi
cd "$(dirname "$0")/../.."
root=$PWD
stage=$(bash candidates/native13/stage.sh)
[[ $stage == "$root"/.local/native12.???????? ]] || exit 1
trap 'rm -rf -- "$stage"' EXIT
led=$(bash tests/node-clear/run.sh --stage)
[[ $led == "$root"/.local/native11.?????? ]] || exit 1
trap 'rm -rf -- "$stage" "$led"' EXIT
cd "$stage/blood-node"
# Use the pinned LED overlay only for its two production files and added suite.
cp "$led"/blood-node/core/{commands,pattern,clear_tests}.blood core/
cp "$root/candidates/native14/transaction_tests.blood" core/
sha256sum --check --status <<'PINS'
7a47973b7db600dede7777a2ae2da5c476faa409695f6e6519ff85ad54cc9158  core/commands.blood
e4fc83e4e7d4167d9494c4a3ce56821cb91c8336a0f79de2b7d2c89e55081b3e  core/pattern.blood
5ae026bef61533f2dfcb5cb3126cc59d8221d1a2feae2c4613bea980812e9ec6  app/main.blood
PINS
sed -i 's/0\.1\.0-native11/0.1.0-native14/g' core/commands.blood
patch -s -p0 --batch --fuzz=0 <<'LED14'
--- core/pattern.blood
+++ core/pattern.blood
@@ -26,0 +27,2 @@
+    pub bound: bool
+    pub outstanding: u8
@@ -39 +41 @@
-        clearFailures:0, outputKnown:false, source:0, edge:0, raw:false, stable:false, armed:false,
+        clearFailures:0, outputKnown:false, bound:false, outstanding:0, source:0, edge:0, raw:false, stable:false, armed:false,
@@ -54,0 +57,4 @@
+
+// A detached scheduler has no physical transaction before the first frame.
+// Hardware owners bind immediately, including before a cancelled first frame.
+pub fn Player.bindOutput(mut p: Player) { p.bound = true }
@@ -159,0 +166 @@
+    if p.outstanding != 0 { return 0 }
@@ -161,0 +169,2 @@
+        if p.bound { p.outstanding = 2 }
+        else { p.clear = false } // consume a logical cancel, not an output ACK
@@ -168,0 +178 @@
+        p.outstanding = 2
@@ -175,0 +186,3 @@
+    p.bindOutput()
+    p.outputKnown = false
+    p.outstanding = 1
@@ -181,2 +194,3 @@
-    if code==2 && (!p.clear || p.clearFault()) { return }
-    p.outputKnown = ok
+    if code==0 || code!=p.outstanding { return }
+    p.outstanding = 0
+    p.outputKnown = ok && (code==2 || !p.clear)
--- app/main.blood
+++ app/main.blood
@@ -11,0 +12 @@
+        player.bindOutput()
LED14
trap 'rm -rf -- "$led"' EXIT
printf '%s\n' "$stage"
