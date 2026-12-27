# Signed replay contract for a replacement platform

This is an **integration test specification with an executable oracle**, not
a firmware build. [replay.py](replay.py) defines a single plan. Use the same
file, peer, synthetic records and timing script for every candidate. Compare
the results per ELF; never add them to physical command counts.

## Adapter

Supply a trusted, offline rig with `Machine`, `Wire`, `GatewayFixture` and
`record` to `replay.replay(rig, build_name, independently_checked_sha256)`.
The board-specific simulator and independent peer are not distributed here.
A checkout alone cannot run this test. Do not feed the verifier identities,
keys, saved profiles or network traces from an actual node.

- **Machine(name, wire, flash)** loads the audited RV32 ELF by name. Expose
  its SHA-256 as `sha` before execution. Check the ELF, application image,
  stack range and blank synthetic layout separately. `run(limit)` starts at
  `esp_app_main` with a bounded virtual deadline. Stop with `stopped` set to
  `plan-complete` only after the last reply. This does not exercise ROM boot.
- **Frames.** `Wire(peer)` exchanges Ethernet frames entirely in memory and
  supplies DHCP, ARP and TCP peer responses. Count TX/RX in `traffic`.
  Do not intercept the application's TCP, WebSocket, auth, invoke, player or
  lamp code. Supply station state and MAC at the radio boundary only.
- **Persistence.** Supply synthetic 336-byte records via the storage ABI.
  `record(0)` needs setup and `record(2)` is the expected saved session.
  Emulate trusted USB input for initial enrollment only. Record the sequence
  of written kinds in `persisted`; carry only `flash` across the simulated
  reset. Do not pre-seed a successful session on the second instance.
- **Clock and pins.** Provide monotone milliseconds, bounded yields, cycle
  reads, fixture randomness, ROM helpers and the C6 register model. Hold
  GPIO9 released. Decode the actual 48 RMT bits in GRB order plus EC20 latch
  on each start, not the commanded colors. Expose `frames` as (ms, RGB0,
  RGB1) triples. This checks programmed values, not emitted light.
- **GatewayFixture(plan, resumed, with_key)** accepts an upgrade, issues a
  disposable signed-login challenge and independently verifies the client
  signature using the expected public key, role and token class. Require
  ping/pong. Drive the generator with decoded replies to real invoke events;
  each yield gives delay in ms, command, arguments and optional idempotency
  key. Track actual upgrade, signature, command, reply and completion state.
  Never mock a verified signature, accepted request or successful LED write.

A pass requires two independently authenticated sessions, the same six
commands in order on each, exactly one initial session write and none after
restart. A green run validates the modeled boundary only, **not** a
replacement for the vendor radio or C runtime.

## Matched run · independent EC20 receiver

The existing offline EC20 receiver checked pin routing, both pulse widths
and the 280 µs reset symbol. Do not use a generic older strip model. The
same external fixture ran both [native10](../../BUILD.md#verify-the-symbol-table)
and the separately staged [native12](../lease-fix/README.md) lease overlay.
Both still use the original platform runtime.

| ELF | First login | Saved login | Signatures verified | Session writes | Programmed on → clear |
| --- | ---: | ---: | ---: | ---: | ---: |
| native10 | 6/6 | 6/6 | 2 | 1 then 0 | 200 ms each |
| native12 | 6/6 | 6/6 | 2 | 1 then 0 | 200 ms each |

Each six-command sequence is device info, Wi-Fi status, pin mode, button
read, one custom frame and device status. The independent receiver saw
RGB `006000` and `000060`, then both zero. All times are simulated.
This is not the six-frame callsign or a new physical cold-boot result.
