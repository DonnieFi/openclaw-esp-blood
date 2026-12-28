# native14 · LED clear acknowledgement + native13 networking

Offline integration candidate, not a replacement for the native10 physical
baseline. Uses the [native13](../native13/README.md) lease changes and
[native11](../../tests/node-clear/README.md) LED changes in a fresh stage.
The historical native11 full-suite failure remains reproducible.

## Contract

- The application binds its one player immediately after lamp initialization,
  **before** polling or processing commands. Even a stop before the first
  color frame needs a successful OFF from the driver. A detached scheduler
  that never submitted anything can consume a logical cancellation without
  acknowledging output. It cannot claim a known color. The first frame
  permanently binds a player even outside the app.
- At most one transaction can be pending. A matching synchronous ACK is
  required; a tick, mismatched operation, or unsolicited ACK is not success.
  This is not an asynchronous driver protocol: matching by type alone cannot
  disambiguate a stale same-type response to a later request.
- Failed OFF leaves output unknown. Three failures latch a fault, block
  local and remote starts and stop retries. Explicit stop can rearm clearing,
  cancelling outstanding completion. Only a successful natural-end clear
  counts a show. Driver acceptance never establishes physical light output.

## Reproduce

Use the pinned [build prerequisites](../../BUILD.md), including `BE` as
in native13. From the repo root:

```sh
bash candidates/native13/stage.sh --test
ROOT=$(bash candidates/native14/stage.sh)
# Supply verified local radio inputs in ROOT as for native13.
(cd "$ROOT" && bash blood-node/tools/build.sh native14)
```

The stage retains the parent directory prefix. Identify builds by digest,
not the scratch name. Two independent stages matched all 45 manifest entries,
the ELF and the packed application. The unchanged builder passed 45 + 2
checks; 15 targeted network checks overlap. The 13 existing test files and
the native11 clear tests are unchanged.

- ELF SHA-256: `3c3e544dcdffabd1e4258b22e76ad8929cb332f87070dd605e08b3155a976789`
- 4 MiB-target app (791888 bytes) SHA-256: `1f5ed967ed0dfb1c988bdb5697cde3d07751535616d52a65782920aadb1766b1`

## Separate RV32 checks

[Strict replay](strict_replay.py) extends the [original contract](../../tests/runtime-contract/README.md).
Put both directories on the Python import path and call
`strict_replay.run(rig, "native14", checked_elf_sha256)` with that external
EC20 rig. The additional case needs `Machine(..., fail_tx=True)` to report
an RMT error on every transmission, recording submissions in `frames`.
No hardware, profiles or production keys are used.

- Six commands per verified login, first and saved. One session write then
  zero. Check exact version, typed responses, a nonzero IPv4 lease and the
  acknowledged final state. Four separate short-lease simulations passed.
- First operation STOP: require three failed OFF submissions and refuse a
  callsign. Removing only the startup bind in a scratch build still passed
  host tests **but failed this check**, as did native13.
- An external driver fault injector also checked one failed final OFF
  followed by success, then three failed OFFs, BOOT and remote lockout and
  explicit-stop recovery. This is simulated register behavior, not a radio
  outage, cold boot or optical verification.
