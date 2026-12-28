# native13 · DHCP renewal and rebinding

Offline candidate on top of [native12](../../tests/lease-fix/README.md).
The tested native10 source tree, its tests and the original builder are unchanged.

With the [build prerequisites](../../BUILD.md) and `BE` set to the clean
blood-esp checkout at `39098ca5f6d9c5b92ae1b49b77b263cda110ee06`, from the repo root:

```sh
bash candidates/native13/stage.sh --test
ROOT=$(bash candidates/native13/stage.sh)
```

The first command runs 15 targeted host checks in disposable storage.
The second prints a fresh source root under `.local/` (the directory name
still has its parent native12 prefix). Supply the verified local radio inputs
under that root as in the build guide, then run
`(cd "$ROOT" && bash blood-node/tools/build.sh native13)`.
The staged network tests do not ship in the app.

## Changes from native12

- SELECTING uses options 50/54 and no client address. After six seconds
  without an initial ACK, restart discovery with a new transaction ID.
- At T1, unicast to the server that granted the lease. At T2, broadcast
  and accept a new responder. Both use the bound IPv4 source and `ciaddr`
  without options 50/54 (RFC 2131, Table 5).
- Use options 58/59 when ordered and within the lease; otherwise use
  half-life and 7/8 defaults. Measure from the most recent REQUEST, not ACK
  receipt. Require a positive lease duration. Reset the client on NAK.
- This is a single LAN with a directly reachable server. The client caches
  its Ethernet address from the ACK, uses fixed retries, and cannot distinguish
  delayed replies to different retries with the same transaction ID.
  No relay, routed renewal, general DHCP compliance or outage claim.

## Offline evidence

15/15 targeted host checks, including packet bytes, reply loss, a delayed
ACK and a second server. The original builder passed 39 + 2 checks; these
counts overlap. All 43 pinned inputs verified. Local RV32 replay exercised
six commands on each of two signed sessions and four short-lease scenarios.
Those simulations use separate bench fixtures, not a physical router or board.

- ELF SHA-256: `78a385b0570bfdc32f481f2fdc090ebe5437c5f8858506489d376672125cabf1`
- 4 MiB-target app (791488 bytes) SHA-256: `7b9c53cde4e184e80d632bb0b431618a557eedd7e3f92ef0bfb5f8448824e1a8`

No LED fix in this candidate. No installation or hardware validation.
