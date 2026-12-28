# native16 · signed node with a Blood A/B store

**Simulator only. Never flash this variant.** The [native15](../native15/README.md)
node and the [Blood store](https://github.com/DonnieFi/esp-blood/tree/5afbb6191e85f0e73f5aa10f7760fdb61c4f70d1/runtime/store)
now run inside **one RV32 ELF**. The ordinary 336-byte settings interface is
unchanged. The adapter below it is deliberately **not** a device backend.

## Where the simulation starts

1. Settings calls `profile_load` and `profile_save` with a 336-byte record.
2. [Media](media.blood) implements the store's Flash trait using a RAM
   image of two 16 KiB slots. The linked Blood code chooses a slot, validates
   the CRC, erases RAM sectors, programs and reads back pages, and commits
   the new magic last. The outer settings code reloads after saving.
3. The [raw fixture](raw_slots.py) supplies or captures **all 32,768 bytes**
   at the two `wifi_flash_*` hooks. It never returns a selected profile or
   implements selection. It compares the entire new snapshot against
   independently packed bytes, including the untouched prior slot.
   Only that snapshot crosses simulated reset.

The normal C API accepts at most 16,368 payload bytes, not a raw device
image. A short or failed read is refused before use or save. The C flash
functions and SDK remain linked; the simulator intercepts the storage hooks.
There is **no physical flash driver** in this substitution. A snapshot transfer
does not simulate power loss partway through a sector operation. See the
[separate interrupted-commit probe](https://github.com/DonnieFi/esp-blood/tree/9184817977d6bf4d5800855014fee06204e063b1/runtime/store-rv32).

## Reproduce offline

Use the [native15 prerequisites](../native15/README.md). Set `ESP_BLOOD` to
an existing local esp-blood checkout containing the private runtime commit
`5afbb6191e85f0e73f5aa10f7760fdb61c4f70d1`. Staging reads two pinned blobs using Git;
it neither switches that checkout nor fetches anything.

```sh
ROOT=$(bash candidates/native16/stage.sh)
# Supply the verified local radio inputs under ROOT as for native15.
(cd "$ROOT" && bash blood-node/tools/build.sh native16)
(cd "$ROOT/blood-node" && sha256sum -c ../abstore.sha256 &&
    sha256sum -c ../.local/native/native16/sources.sha256)
```

Staging prints a warning on stderr and leaves `SIMULATION-ONLY.txt` in
the staged root. Both `blue-4m.bin` and `native16.bin` are simulator artifacts,
not installation images.

Use **both** manifests. The unchanged builder inventories 48 entries;
`abstore.sha256` separately covers the imported source and package.
The two fresh stages matched both manifests and both artifacts.

- ELF SHA-256: `c6c8c8d4c77be59b6e98df0d1284739bdc385cf58a8d8da3498ebd927a5ad230`
- Simulator build app (794576 bytes) SHA-256: `3167653589ebc143488002f89235f12cd4325db75e850335a5e3795314338c5d`

For signed replay, put this directory, `candidates/native14` and
`tests/runtime-contract` on the Python import path and use the external
[EC20 fixture](../../tests/runtime-contract/README.md). Call
`raw_slots.run(base, "native16", checked_elf_sha256)`, where `base` is the
original rig. It must provide the machine's storage hooks, telemetry and
driver-fault support as well as the unmodified peer. No real keys, traces,
profiles or network access are needed. The external simulator is not bundled.

## Evidence on this ELF

- Original builder 47 + 2 checks, plus 15 overlapping targeted network checks.
- Six signed-session commands on first login and six after reset, one write
  then none. Instruction hooks observed two Blood loads, one save and four
  verified program calls on enrollment; one load and no save on restart.
- Short media length rejected even with valid data in RAM. With a newer
  corrupt B, the older saved A authenticated without rewriting. A separate
  compiled-function check rejected a short read before saving.
- The initial implementation duplicated a 32 KiB aggregate on the stack
  and failed the unchanged 8,192-byte reserve. Direct initialization left
  38,248 bytes untouched instead of 5,480 during the synthetic enrollment.
  This is an observed pattern scan, not a worst-case stack guarantee.
- Additional bench runs: early OFF rejection and recovery tests, failed
  final OFF with retry and three-failure lockout, and four lease cases
  (60/120 seconds, with/without reply loss). Both loss cases reauthenticated
  without an extra settings write.

The application is Blood, not the old C node. C services for scheduling,
clock setup, register access and radio integration, assembly, ROM helpers
and proprietary vendor libraries remain. This does not demonstrate an
independent Wi-Fi runtime, a bootloader replacement or live recovery.

## Session-save failures across reconnect

[save_recovery.py](save_recovery.py) uses the same raw media rig. Run
`save_recovery.run(base, "native16", checked_elf_sha256)` with the same
imports and trusted EC20 simulator as above. It runs four cases:

| First attempted save | First status | After signed reconnect | Signed restart |
| --- | --- | --- | --- |
| Normal | saved | no rewrite | no rewrite |
| Storage returns an error | not saved | retry saves | no rewrite |
| Storage reports success but discards the data | not saved | retry saves | no rewrite |
| Prerequisite read reports only 336 bytes | not saved, no write attempted | retry saves | no rewrite |

Each case verifies the entire initial and final media image, actual attempt
counts, one durable write, disconnect via a simulated 250 ms station loss,
a new signed session, and a fresh CPU instance with only the resulting
snapshot carried across. The peer verifies signatures and ping/pong. The
checks require a failed first save to be reported as such even though login
succeeded.

For the full matrix instead of the four-case smoke run:

```python
rig = raw_slots.make_rig(base)
for fault in (None, "denied", "dropped", "short"):
    for with_key in (False, True):
        save_recovery.reconnect(rig, "native16", checked_elf_sha256, fault, with_key)
```

All eight combinations passed across the two byte-identical builds, with
the reconnect peer either omitting or repeating the unchanged token. That
is 24 **simulated** sign-ins (three per case), not a physical outage test.
