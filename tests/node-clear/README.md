# native11 clear-ack candidate (host only)

From the repository root, with Blood 0.0.25, Bash, GNU coreutils and patch on PATH:

```sh
python3 tests/node-guard/run.py       # native10: passes by reproducing both defects
bash tests/node-clear/run.sh         # native11: three regressions + four unchanged successes
stage=$(bash tests/node-clear/run.sh --stage)
printf '%s\n' "$stage/blood-node"    # fresh candidate source tree, not a firmware build
```

The runner pins native10 by SHA-256 of the ordered `sha256sum` listing for
`inputs` in `run.sh`, relative to `blood-node/` with the C locale. It applies
the embedded patch only to scratch copies of the real player and commands.
Host checks use a temporary core/ws workspace. `--stage` instead keeps the full
source inputs, original workspace and builder under `.local/`, plus the new
tests. It neither generates the upstream network package nor builds an image.
The staged device info and status identify `0.1.0-native11`.

The board calls `tick → lamps.pair → ack` synchronously. Host tests supply
driver results, not physical observations. Stop, frame failure and natural end
all block new starts until a successful clear. After three failed clear attempts
(one per display call), retries stop. `led.clearPending` stays true and
`clearFault` becomes true. A fresh stop can rearm this budget after exhaustion;
it cancels any outstanding completion. Only a normal end followed by a successful
clear counts, including a successful retry. While unresolved, `outputKnown` is
false and both colors are null. A driver ACK is never optical readback:
`physicalState` stays unknown.

The historical `boot hold and bounce do not queue` test in
`core/pattern_tests.blood` expects another BOOT start after a stop tick **without**
an ACK. It remains unchanged and fails on the candidate at line 45. Consequently
the unmodified builder's full historical suite does not pass for native11.
The focused suite tests both sides of that ACK boundary; it is not a release gate.

Qualification status: **blocked**. With the pinned upstream network package
and all 12 radio archive checksums verified, the unchanged builder passed
`blood check` but reported 41/42 across core, ws, led and stream, stopping
before image generation. The separate client test run passed 2/2. A change
to the legacy test contract requires explicit review; do not suppress the
failure. The client handshake still advertises its original protocol client
version; use device info or status to identify this candidate.
