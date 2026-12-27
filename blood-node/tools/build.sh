#!/usr/bin/env bash
# Offline, no hardware access. Requires release headers/toolchain and verified blob extraction.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
name="${1:?new build name, e.g. native04}"
[[ "$name" =~ ^native[0-9]+$ ]]
: "${BE:?set BE to nskier/blood-esp}"
test "$(git -C "$BE" rev-parse HEAD)" = 39098ca5f6d9c5b92ae1b49b77b263cda110ee06
test -z "$(git -C "$BE" status --porcelain --untracked-files=no)"
export PATH="$PWD/.local/blood:$PWD/.local/ba/node_modules/.bin:$PWD/.local/llvm/usr/lib/llvm-19/bin:$PWD/.local/esptool/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
blood --version | grep -F 'blood 0.0.25'
out="$PWD/.local/native/$name"
test ! -e "$out"
if ! [ -d blood-node/generated/blood_net ];then blood-node/net/prepare.sh "$BE/net/blood_net" blood-node/generated/blood_net; fi
for file in blood-node/net/overlay/*.blood; do cmp "$file" "blood-node/generated/blood_net/$(basename "$file")"; done
(cd .local/native/radio-v040 && sha256sum -c ../radio.sha256)
(cd blood-node; blood check; blood test core ws led stream --engine native; blood test generated/blood_net -k 'active open client' --engine native)
"$BE/tools/blood-esp" build "$PWD/blood-node/app" blue.main -o "$out" --name "$name" --keep-ir --json --wifi --blobs-dir "$PWD/.local/native/radio-v040" --wifi-stack-kb 148 --tiering flash --opt Oz
# Never flash the default 16MB upstream image. Repack from ELF for 4 MiB.
( cd "$out"
  esptool --chip esp32c6 elf2image --flash-mode dio --flash-freq 80m --flash-size 4MB -o blue-4m.bin "$name.elf"
  esptool --chip esp32c6 image-info blue-4m.bin
  llvm-size -A "$name.elf"
  llvm-nm "$name.elf" > symbols.txt
  grep -q '40857000 .* _wifi_heap_end' symbols.txt
  grep -q '4087c000 .* _stack_top' symbols.txt
  for sym in 'blue_blue.run' 'eyes_eyes.connect' 'eyes_eyes.invoke' 'eyes_eyes.stock_hex' 'eyes_eyes.port' 'lamps_lamps.pair' 'blood_net_blood_net.NetStack.dial' 'ws_ws.parse'; do grep -qF "blood\$$sym" symbols.txt; done
  if grep -Eq 'esp_openclaw_|cJSON_|lwip_|vTaskStartScheduler|xTaskCreate' symbols.txt;then exit 1;fi
  test "$(stat -c%s blue-4m.bin)" -le 1536000
  sha256sum "$name.elf" blue-4m.bin >SHA256SUMS
  sha256sum -c SHA256SUMS
)
( cd blood-node; find app core led ws stream generated/blood_net -name '*.blood' -type f -print0 | sort -z | xargs -0 sha256sum;sha256sum workspace.blood ) >"$out/sources.sha256"

