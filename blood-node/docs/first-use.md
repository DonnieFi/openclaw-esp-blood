# First use and transport — proposed release gates

**Design only.** Native10 uses a signed client challenge over plain WebSocket
on a trusted, isolated IPv4 LAN. It provides neither transport confidentiality
nor authenticated server identity. Do not send production credentials over
that channel. No installer, credential file, transport library or new trust
anchor is shipped here.

## Preserve the device, not a copy of a bench

1. The operator selects an unpaired test board and an isolated test Gateway.
   Confirm a fresh profile through a read-only check. Unknown state, invalid
   length, ambiguous recovery or an existing pairing means **stop**. Do not
   erase, overwrite or regenerate an identity. Never restore another board's
   settings. Use disposable test values, not a real account or network.
2. Use an explicitly trusted local USB connection for initial enrollment.
   A proposed local helper must use protected input, not command arguments,
   shell history or logs. Verify the board and intended Gateway identity
   independently with the operator. Generate a unique seed with an established
   OS secure random source; hold it only in memory for transfer. Require a
   short-lived, single-use, node-only setup grant. No default or fleet secret.
3. [Current USB parsing](../app/settings.blood) accepts a 336-byte record
   plus a 32-byte transfer digest. The digest catches corruption, not an
   unauthorized host. Initial USB setup persists identity without the grant
   (kind 0); kind 1 is transient. On retry retain the identity and request
   a fresh grant. Kind 2 is the saved device session. The separate kind 3
   ROM staging path can put a setup grant on flash and is **not** part of
   this proposed workflow.
4. Provision a versioned server trust policy out of band **before networking**.
   The current record has no such field. Define storage, atomic migration and
   recovery before shipping; never overload the existing token or seed fields.
   Pair only after verified transport, a signed challenge, correct node role,
   explicit operator approval and a valid Gateway response. Confirm session
   save by readback, then reconnect with the same identity, without USB.
   Redact all logs. A record checksum is not encryption at rest: protect
   board access and backups; do not change eFuses as part of this experiment.

## Transport decision

Evaluate a maintained TLS client such as Mbed TLS, using its documented
nonblocking I/O callbacks over the [existing Blood TCP stream](../net/).
A C TLS dependency is a declared boundary, not a pure-Blood claim. Do not
implement cryptography here. Check supported builds, licensing, trusted
entropy, reliable certificate time, stack and heap high-water marks, binary
size and worst-case display servicing gaps before choosing it. No trusted
clock or entropy source means no enrollment.

Require authenticated WSS with a private trust anchor provisioned offline,
certificate chain and validity checks, and exact endpoint identity (IP SAN
for a literal address). No trust-on-first-use, redirects to other identities,
plaintext fallback or skipped verification. Verify TLS **before** HTTP
upgrade or any auth data. Bound partial reads, writes, handshake time and
retry backoff. Keep the existing signed challenge inside TLS. On revocation
stop retrying the old grant; require fresh operator authorization. Plan
overlapping trust anchors for rotation, tested rollback and removal of
the retired anchor. Never bootstrap trust from an unauthenticated peer.

## Isolated acceptance matrix (not yet run)

Use a disposable local authority, two synthetic Gateway identities and
in-memory flash and frame adapters. Capture only pass/fail, counts and sizes.

| Scenario | Required observation |
| --- | --- |
| Blank profile, correct endpoint and approval | One identity, one grant, confirmed save, saved sign-in after restart |
| Partial, corrupt or stale USB packet; occupied board | No replacement, no grant transmitted, prior record intact |
| Reset during first save or token rotation | Recover last complete record or require enrollment; never synthesize a new identity on retry |
| Wrong SAN, expired certificate, untrusted issuer or missing time | Close before upgrade; zero grants or signatures sent |
| Plain WebSocket, refused TLS or redirect | No downgrade or alternate endpoint |
| Replayed, expired or wrong-role grant; revoked session | No new paired state, no secret output; operator recovery |
| Interrupted handshake, exhausted buffers or lost link | Bounded exit and backoff, no stale dispatch, display still serviced |
| Trust rotation and rollback | Approved overlap succeeds, retired trust rejected, recoverable old state |

A green simulation is not hardware approval. Verify the [runtime boundaries](runtime-boundary.md)
and resolve the [lease](../../tests/lease-guard/README.md) and
[clear-ACK](../../tests/node-clear/README.md) blockers before a separately
authorized bench trial.
