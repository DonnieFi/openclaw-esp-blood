# blood_net outbound client overlay

This overlay derives from the public `blood_net` package supplied as the first
argument to `prepare.sh`; its README and source notices are preserved. It
replaces three public files with modified copies and appends two client tests.
The upstream files are never modified. The overlay is tied to the supplied
snapshot, not arbitrary future releases. See the [upstream MIT notice](LICENSE.blood-esp).

```
# BE points at the pinned nskier/blood-esp checkout; put Blood 0.0.25 on PATH.
./prepare.sh "$BE/net/blood_net" /path/to/new-directory
cd /path/to/new-directory
blood check
blood test -k 'active open client'
```

Construct `NetStack.new(mac, ip, 0)` (zero disables passive opens), call
`stack.dial(gateway_ip, gateway_port, local_port, isn)` and continue calling
`stack.poll()`. Slot 0 is the sole connection; use `conn_state(0)` or
`conn_is_open(0)` to observe progress. The caller chooses a fresh ISN and
must always supply its configured fixed on-link gateway address. A missing ARP
entry triggers an ARP request and returns false; poll for the response and call
again. False also denotes invalid arguments or a busy slot; true means a SYN is
in progress or the matching connection is established, not that the handshake
succeeded. Initial frame send failure still leaves a pending attempt for retry.
Use the existing `close_conn(0)` and poll to drive graceful FIN. The SYN retry
uses exponential backoff, at most eight retries, and a 10-second state deadline.
The destination must be directly ARP reachable; this addition does not implement
routing or gateway next-hop selection. Do not retry in a tight loop while ARP is
unresolved: the caller must pace ARP requests.

The profile uses one TCP connection, a 2048-byte receive ring, and an 8192-byte
transmit ring. It leaves the upstream non-TCP buffers intact. The upstream test
suite contains four-connection assumptions; the targeted active-open tests are
appropriate for this one-slot profile. These are host tests. The later native10 integration also completed a physical
Wi-Fi, DHCP, TCP and Gateway session on the Blue Eyes C6.
