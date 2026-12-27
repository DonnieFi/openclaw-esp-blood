# native12 candidate — DHCP lease lifetime

This is a separate, offline overlay on the pinned native10 build inputs, not
native11 or a release. Set `BE` to the clean local blood-esp checkout at
`39098ca5f6d9c5b92ae1b49b77b263cda110ee06`. From the repository root with
Blood 0.0.25, Bash, Git, GNU coreutils, sed and patch:

```sh
bash tests/lease-fix/run.sh
ROOT=$(bash tests/lease-fix/run.sh --stage)
```

The first command runs host tests and removes its scratch tree. The second
prints and retains a fresh root under `.local/`. Its `blood-node/` includes
the unchanged builder and preparation script. Only the staged stack and
pinned DHCP overlay plus the two command version labels differ. The normal
local build prerequisites (including verified radio inputs) are **not**
copied. The test fixture is not part of the staged firmware.

The in-memory Ethernet mock exchanges real client/server DHCP packets with
option 51 set to 60 or 120 seconds and checksums rebuilt. Each case checks
silence until half-life, then a REQUEST. An ACK keeps TCP open through the
original deadline. Without a reply, the first poll at expiry must retire
the IP before the queued RST, TCP data or an old-address ARP reply can leave.
After expiry or explicit restart, late ACKs cannot replace a fresh
Discover → Offer → Request → ACK, even when the address is reused.

Scope: the existing broadcast REQUEST format, five-second renewal retries,
and time sampled at poll entry. While renewing, REQUESTING retains the IP;
the application uses `has_ip()`. Transaction IDs advance within one stack,
not across boot. No server-specified T1/T2, full DHCP conformance, signed
Gateway replay, RV32 build or hardware behavior is established by these tests.

## Separate offline qualification of this candidate

Two clean staged builds matched in all 43 source hashes, ELF and packed
application bytes. The unmodified [builder](../../blood-node/tools/build.sh)
passed its 39 host and two active-open tests in each build. The seven
focused checks above overlap with the builder; do not sum them.

- ELF SHA-256: `9cdbcbc5e45baaea93a8232a577f37c36d370abf78ab91fefd748b295070d63d`
- 4 MiB-target app SHA-256: `40f405e037bf00e1c22744a80a3ae97a02b799cbf78c47fc09ebe405f02e4f0e`
- 790,688 app bytes (+320 over native10). Offline inspection found
  745,312 bytes free in the synthetic slot. No real flash was read.

An external RV32 harness supplied DHCP option 51 in the ACK and kept the
station link up. All times below are simulated, relative to the first ACK.
With replies, each lease renewed twice with no new Gateway session. In the
loss cases the peer dropped every renewal response and responded to a
fresh discovery. No additional settings write was needed for the saved login.

| Lease | First renewal | Unanswered requests in loss case | Rediscovery | Verified logins in loss case |
| --- | ---: | ---: | ---: | ---: |
| 60 s | 30,000 ms | 6 | 60,000 ms | 2 |
| 120 s | 60,000 ms | 12 | 120,000 ms | 2 |

The same short-lease probe rejected native10 for missing renewal. These
four external simulations are separate from the portable host tests.
No physical outage, new-address migration, vendor radio or overnight run
has been tested. This candidate **does not include** the separate native11
clear-ACK change and is not an upgrade recommendation.
