# Native10 lease expiry: passing here reproduces a defect

With Blood 0.0.25, Git and GNU coreutils, set `BE` to a clean local
[blood-esp checkout](https://github.com/nskier/blood-esp/tree/39098ca5f6d9c5b92ae1b49b77b263cda110ee06).
From the repository root run `bash tests/lease-guard/run.sh`. The driver creates
a fresh package under `.local/` from the pinned upstream and this repository's
overlay. The upstream Ethernet mock supplies frames and time; no sockets,
board or saved settings are involved.

Both host tests complete a real in-memory Discover → Offer → Request → ACK.
They then change only the bound lease duration, withhold renewals and advance
the clock. A **60 s** lease produces no renewal at the sampled times. A
**120 s** lease produces a request at 60 s and at each 5 s sample through
expiry. In both cases the client still reports BOUND and the old address one
millisecond after expiry. Explicit DHCP re-enable on a new link clears it
and allows a second bind. That is not automatic expiry handling.

## Separate application observation (offline, not run by this script)

An independent local RV32 harness ran the unmodified native10 ELF (SHA-256
`f11e2f79c7c94e05b3bdb92740ebc1112d91a04b9d654fef9969e3219cabda86`).
It supplied the lease in the ACK itself, dropped all renewal replies and
sent status requests through a simulated signed Gateway session. Times are
simulated milliseconds after ACK, not wall time.

| Lease | Unanswered requests observed | Last same-IP wifi.status reply |
| --- | ---: | ---: |
| 60 s | 0 | 80,008 ms |
| 120 s | 17, starting at 60,000 ms | 140,011 ms |

In each trial an injected 250 ms link loss led to another DHCP bind and
verified sign-in with saved session state. The host tests above are the
portable reproduction of the stack defect, not the external emulator.

**Release blocker:** renew short leases, retire expired addresses before
dispatch, invalidate stale connections and verify rebind plus sign-in.
Do not infer recovery on a physical network from the injected link event.
