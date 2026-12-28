# One Wi-Fi reconnect on native10

**Blue Eyes rejoined Wi-Fi and opened a new authenticated Gateway session
without rebooting.** This was one managed client reconnect on 27 Dec 2026,
not a power cycle, a long outage or an endurance test.

## What changed

The board stayed powered. The controller received one Reconnect request
for the verified wireless client. No access point was restarted, no network
settings were changed and no credentials were supplied to the board.

- **Controller:** The request was acknowledged in 71 ms. A later station
  record showed the same client with a new association and the original
  reservation. Its association uptime advanced from 14 to 64 seconds.
- **Gateway:** The same paired identity and address returned with a new
  connection timestamp **4.652 s after the start of the request**. This
  measures request to Gateway connection, not time without radio service.
  The first successful status reply arrived at +5.869 s.
- **Board:** Across the first and last replies, uptime advanced 82.853 s
  while the host measured 82.851 s. The session count rose from 1 to 2
  and the saved-session flag stayed true. No re-pairing was needed.

## Measurements

Times in the first column are host receipt times relative to the controller
request. The next two columns are measured from board startup. These are
four separate `device.status` replies, not additions to the original
[25-call benchmark](hardware10.md).

| Reply offset (ms) | Uptime (ms) | Session ready (ms) | Sessions | Invalidations | Free Wi-Fi heap (bytes) |
|---:|---:|---:|---:|---:|---:|
| −475 | 852254 | 6340 | 1 | 0 | 203568 |
| +5869 | 858595 | 857608 | 2 | 1 | 203296 |
| +17504 | 870235 | 857608 | 2 | 1 | 203568 |
| +82376 | 935107 | 857608 | 2 | 1 | 203568 |

In the [Gateway loop](../app/gateway.blood), `reconnects` counts invalidated
links, not successful logins. The new session count and ready timestamp
confirm recovery. The last status request started 63.201 s after the prior
reply, with no intervening status calls. Protocol traffic could continue.
All four samples reported zero command errors and LED faults.

## Limits

The first station lookup after the request was inconclusive. Later UniFi
records showed a new association, but the two whole-second fields
`assoc_time` and `latest_assoc_time` differed by one second in the final
sample. They do not establish the exact radio outage duration or the
number of radio attempts. The early Gateway registry snapshot still showed
the old connection; subsequent snapshots agreed on the new one.

Free Wi-Fi heap briefly fell by 272 bytes and returned to baseline.
These snapshots do not rule out slow leaks. This run did not test a
sustained outage, [DHCP lease expiry](../../tests/lease-guard/README.md)
or overnight stability. Device identifiers, credentials and raw logs
are excluded.
