#!/usr/bin/env bash
# Offline RAW MEDIA simulation only. This is not a hardware firmware target.
set -euo pipefail
if (( $# )); then echo 'usage: bash candidates/native16/stage.sh' >&2; exit 2; fi
: "${ESP_BLOOD:?set ESP_BLOOD to a local esp-blood checkout with the runtime epic}"
runtime=$(cd "$ESP_BLOOD" && pwd)
revision=5afbb6191e85f0e73f5aa10f7760fdb61c4f70d1
cd "$(dirname "$0")/../.."
root=$PWD
stage=$(bash candidates/native15/stage.sh)
[[ $stage == "$root"/.local/native12.???????? ]] || exit 1
trap 'rm -rf -- "$stage"' EXIT
cd "$stage/blood-node"
mkdir abstore
for file in package.blood store.blood; do
    git -C "$runtime" show "$revision:runtime/store/$file" > "abstore/$file"
done
sha256sum --check --status <<'PINS'
9caf0ee68cde7c188f0b6bfbfcb4b9270c0934caecf2833e8695a6b5ef433380  abstore/package.blood
e3f093ec51855d8b78b0b94fe3be23dd9e67d26f3e352875e7c4df4dea3cbd95  abstore/store.blood
a06982bfa6caf2bf7f39036a551e0852a6ef292a2d76771055d1a1d99c2f11f5  app/settings.blood
a533046cea9587412eb6406bd6ce7ed92ff691bd276be9f7190482ca9af7562b  app/package.blood
60f6e61bd9fcd5103b31bf5769fff47f61deb6b453ce9be3bfaf8d4bfcacd4d1  workspace.blood
b1eb6a0c31ce61d5536f76ee337dc89c80bfdee1c1aed25ebc92740b8ed5a663  core/commands.blood
PINS
sed -i 's/0\.1\.0-native15/0.1.0-native16/g' core/commands.blood
sed -i '/^        "app"$/i\        "abstore"' workspace.blood
sed -i '/^    deps: \[$/a\        Dep { name: "abstore", source: .Path { path: "../abstore" } },' app/package.blood
sed -i 's/Radio\.flash_load(/profile_load(/g; s/Radio\.flash_save(/profile_save(/g' app/settings.blood
cp "$root/candidates/native16/media.blood" app/
# The original builder only inventories its original package directories.
sha256sum abstore/*.blood > "$stage/abstore.sha256"
warning='SIMULATION ONLY: native16 uses raw RAM slots. Never flash blue-4m.bin or native16.bin.'
printf '%s\n' "$warning" > "$stage/SIMULATION-ONLY.txt"
printf '%s\n' "$warning" >&2
trap - EXIT
printf '%s\n' "$stage"
