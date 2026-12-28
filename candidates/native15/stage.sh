#!/usr/bin/env bash
# Replace one service in a fresh native14 source tree, never the SDK.
set -euo pipefail
if (( $# )); then echo 'usage: bash candidates/native15/stage.sh' >&2; exit 2; fi
cd "$(dirname "$0")/../.."
root=$PWD
stage=$(bash candidates/native14/stage.sh)
[[ $stage == "$root"/.local/native12.???????? ]] || exit 1
trap 'rm -rf -- "$stage"' EXIT
cd "$stage/blood-node"
sha256sum --check --status <<'PINS'
5da470d690221a646c0aae0fc3a64ff37e82584a7cb7be368b87a60b2284c38b  led/lamps.blood
3c7a4d3b829d3d29fffdaac22adf54044abfbf9d0e2cddf7a9dbf66e8b67acab  core/commands.blood
PINS
sed -i 's/0\.1\.0-native14/0.1.0-native15/g' core/commands.blood
cp "$root"/candidates/native15/{clock,clock_tests}.blood led/
patch -s -p0 --batch --fuzz=0 <<'CLOCK'
--- led/lamps.blood
+++ led/lamps.blood
@@ -7 +6,0 @@
-    fn cpu_freq_mhz() -> u32 = "esp_cpu_freq_mhz"
@@ -57 +56,3 @@
-    let mhz = Reg.cpu_freq_mhz()
+    let sysclk = Reg.mmio_read32(0x6009_6110)
+    let cpuf = Reg.mmio_read32(0x6009_6118)
+    let mhz = clock_mhz(sysclk, cpuf)
CLOCK
trap - EXIT
printf '%s\n' "$stage"
