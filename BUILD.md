# Build and verify the C6 node

This is a buildable **application** and evidence, not a flash dump or a first-use installer. All commands below run from the repository root without accessing a board.

These commands build the **native10 hardware baseline** from the repository root.
A build name only labels the output; it does not select a different implementation.
The [staged experiments](README.md#offline-candidates) are separate.
**Never install a candidate BIN.** In particular, native16 uses simulated storage
even though the unchanged builder emits ordinary-looking filenames.

## Dependencies

Tested on Linux x86-64 with [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25), Clang/LLVM/LLD 19.1.7 with the RISC-V backend, Python 3.13 and esptool 5.7.0. Put the tools on `PATH`. Set `BE` to the absolute path of a clean [nskier/blood-esp checkout](https://github.com/nskier/blood-esp/tree/39098ca5f6d9c5b92ae1b49b77b263cda110ee06) at `39098ca5f6d9c5b92ae1b49b77b263cda110ee06`. The builder checks this revision.

Use a fresh source tree. The [builder](blood-node/tools/build.sh) reuses
`blood-node/generated/blood_net` if present and compares only the overlay
files against their sources. It also prepends four optional directories to
`PATH`: `.local/blood`, `.local/ba/node_modules/.bin`,
`.local/llvm/usr/lib/llvm-19/bin` and `.local/esptool/bin`. You do not need
to create these. Leftover tools there can override the ones checked below.

Export `BE` in the shell that will run the build; a shell variable alone
will not reach the child script.

```sh
export BE
"$BE/tools/blood-esp" doctor
blood --version
esptool version
```

For Wi-Fi, obtain the original [esp-wifi-sys-esp32c6 0.4.0 crate](https://crates.io/crates/esp-wifi-sys-esp32c6/0.4.0) locally. The [extractor](blood-node/tools/radio.py) checks its pinned SHA-256 before reading twelve named archives. Do not substitute a different radio revision. Review the upstream licence and vendor terms before distributing a linked image.

```sh
mkdir -p .local/native
curl --fail --location --proto '=https' --proto-redir '=https' \
  https://static.crates.io/crates/esp-wifi-sys-esp32c6/esp-wifi-sys-esp32c6-0.4.0.crate \
  -o .local/native/radio-v040.crate
python3 blood-node/tools/radio.py .local/native/radio-v040.crate \
  .local/native/radio-v040 > .local/native/radio.sha256
bash blood-node/tools/build.sh native10
```

The [builder](blood-node/tools/build.sh) generates the active-open TCP package, checks the overlay, runs the native Blood suites, reserves a 148 KiB application stack and repacks the ELF for **4 MiB, DIO, 80 MHz**. It checks selected symbols including the Blood login, invocation and pixel driver, as well as the expected stack boundary. It refuses to overwrite a previous output directory. Use a fresh output directory when reproducing native10.

The generated `SHA256SUMS` checks the files from **this build**. Compare the
packed app separately with the [hardware baseline](blood-node/docs/hardware10.md):

```sh
echo "0b1d2553d981179a46b5d53c9dfcc9a6eb1e684e84a1937abc0fa045756fafe5  .local/native/native10/blue-4m.bin" | sha256sum -c -
(cd .local/native/native10 && sha256sum -c SHA256SUMS)
(cd blood-node && sha256sum -c ../.local/native/native10/sources.sha256)
(cd blood-node/chat && python3 -m unittest test_eyes.py)
(cd blood-node/docs/hardware10 && sha256sum -c SHA256SUMS)
```

Expected app: `.local/native/native10/blue-4m.bin`, 790,368 bytes. Compare packed app bytes, not debug ELF files that may contain toolchain paths.

Optional host property tests: use Node.js 24+ with `@anomaly/tear` 0.4.0 installed globally, then run `TEAR_ROOT="$(npm root -g)/@anomaly/tear" node --test tests/*.tear.test.mjs`.

## Verify the symbol table

[symbols.txt](symbols.txt) is the unfiltered `llvm-nm` listing from the native10 application ELF, not the separate bootloader or a flash dump. The build already writes a local copy. With LLVM 19.1.7, compare the full listing first, then display a short selection:

```sh
llvm-nm .local/native/native10/native10.elf | cmp - symbols.txt
grep -F -e 'blood$blue_blue.run' -e 'blood$eyes_eyes.invoke' \
  -e 'blood$blood_net_blood_net.NetStack.dial' -e 'blood$lamps_lamps.pair' \
  -e ' esp_flash_save' -e ' wifi_rt_now_ms' symbols.txt
```

| Artifact | SHA-256 |
|---|---|
| `native10.elf` | `f11e2f79c7c94e05b3bdb92740ebc1112d91a04b9d654fef9969e3219cabda86` |
| `symbols.txt` | `1e627b88ea86baf76e45c474c5605210ada3d55e5adbd76b77540780595af8f4` |

Local labels and compiler-generated names are included. Symbol counts do not measure how much of the binary was written in a language. Inlining can erase function boundaries; a symbol list alone cannot establish execution, provenance or absence of a dependency. Use the build inputs and [hardware report](blood-node/docs/hardware10.md) alongside it.

## Before using any hardware

- The generic upstream BIN has a **16 MiB** header. Do not flash it to the 4 MiB Blue Eyes. Do not erase the entire module. Verify the silicon, flash capacity, original partition map, rollback image and device identity before any app-only write.
- The measured factory slot began at `0x10000` and held 1,536,000 bytes. The [runtime flash store](https://github.com/nskier/blood-esp/tree/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/compiler/wifi_rt) needs two dedicated 16 KiB areas at `0x3E0000` and `0x3E4000`. These must not overlap data or OTA partitions. Never assume another board has this layout.
- A fresh device enters [setup](blood-node/app/settings.blood) before joining Wi-Fi. It needs a private identity seed, local network profile, Gateway endpoint and one-time setup token. Generate a unique identity per board. Do not copy another device’s settings. Approve only the exact node identity and intended six commands. The token is replaced by a saved device session after approval.
- The USB setup receiver is included; the lab-specific sender, device IDs, pairing records and debug recovery helpers are **not**. There is no plug-and-play provisioning tool yet. Treat the device and its backup as sensitive. Never commit captures or populated images.
- Keep this experiment on a trusted, isolated same-subnet LAN. The client uses plain WebSocket transport. Do not weaken an existing Gateway’s security settings for an experiment.
