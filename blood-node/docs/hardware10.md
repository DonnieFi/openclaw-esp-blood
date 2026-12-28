# Blue Eyes Blood · native10 hardware report

**27 December 2026 · physical Reil Industrial Blue Eyes ESP32-C6FH4, 4 MiB.** The installed node was paired and connected. We received 25/25 replies, verified four plays, counted 22 programmed frames, and observed no reported LED fault. The last status had both pixels cleared. This is a bounded bench run, not a production certification.

[Four-page comparison](blue-eyes-comparison.pdf) · [One-page diagram](blue-eyes-native.pdf) · [Interactive, offline diagram](blue-eyes-native.html) · [Summary JSON](hardware10/report.json) · [All six builds](hardware10/comparison.csv)

## What “in Blood” means

The node application, DHCP/ARP and TCP client, WebSocket handling, signed OpenClaw session, command dispatch, button handling and two-pixel RMT player run on the C6 in Blood. There is no stock C OpenClaw node, FreeRTOS, lwIP or Python relay in the device path. This is **not** a wholly Blood binary. The existing bootloader, C and assembly runtime and Espressif radio binaries remain. A normal OpenClaw Gateway still runs off-board.

The compiler was Blood 0.0.25 targeting RV32 via [nskier/blood-esp](https://github.com/nskier/blood-esp/tree/39098ca5f6d9c5b92ae1b49b77b263cda110ee06). Vincent Koc’s [Blood Anything 0.3.0](https://github.com/vincentkoc/blood-anything/releases/tag/v0.3.0) assisted with two small functions: the cue selector (240/240 distinct host inputs) and an adapted stock hex helper (256/256 byte values). The application was not auto-translated as a whole. [REA 7.1.0](https://github.com/mvanhorn/rea/tree/322824cfdf4614285091d56943686a63168a056d) inspected the ELF and a synthetic 4 MiB layout. That static check is independent of physical execution.

## Chain of evidence

1. **Install.** A ROM check verified the existing native05 installation, physical device and partition table. Only the 790,368-byte application at 0x10000 was replaced. Independent post-write ROM reads matched the expected app and original table. The bootloader, identity and configuration were retained. Final readback: 17:51:21.777 AST. Application SHA-256: `0b1d2553d981179a46b5d53c9dfcc9a6eb1e684e84a1937abc0fa045756fafe5`.
2. **Recover setup.** One USB observation stayed in ROM download mode. The next saw no serial bytes. Neither sent a setup packet. After a brief debug halt verified that the running app was waiting for a token with an empty receiver, execution resumed. A single 368-byte mode-2 transfer used the existing identity. No secret or raw packet is in the export.
3. **Connect.** At 17:58:19.550 AST the C6 reported ready. The production Gateway welcomed the client with 34,513 bytes. This exceeded the earlier 24,576-byte limit but fit the 49,152-byte receiver. The exact registered device and node agreed on the name, node-only role, six commands and reserved address. The station and client entries both indicated a fixed lease. The controller's current-address field was absent; the fixed and last addresses matched the board and Gateway. No addresses or keys are included.
4. **Observe.** Initial inspection 3/3, benchmark 16/16, first post-button inspection 3/3, final non-actuating inspection 3/3. Commands exercised: `device.info`, `device.status`, `wifi.status`, `gpio.mode`, `gpio.read`, `gpio.write`. Exactly **two** calls requested light shows. These are not 25 distinct patterns.
5. **Cross-check.** All 22 requests before the serial monitor closed produced matching board invocation markers. A second source, the Gateway, confirmed the last three calls after the monitor closed at 18:04:14.679 AST. Status was call 24 (18:04:32.696); call 25 was Wi-Fi status (18:04:34.376). The single device session had no reported reconnects or errors. The session record was saved and read back; physical power-loss recovery has **not** been demonstrated.

### Login intervals

| Event pair | Milliseconds | Clock |
|---|---:|---|
| Setup transmission to ready | 4,593.571 | Host monotonic |
| Wi-Fi ready to DHCP lease | 197 | C6 |
| DHCP to TCP SYN, including client retry interval | 650 | C6 |
| SYN to TCP established | 10 | C6 |
| TCP established to WebSocket upgrade | 8 | C6 |
| Upgrade to signature marker | 65 | C6; signing work itself 64 ms |
| Signature marker to ready | 271 | C6 |
| **Wi-Fi ready to session ready** | **1,201** | **C6; sum of the five intervals** |

The device was already running and waiting for setup. Neither uptime at login nor the host setup interval is a cold-boot measurement. Wi-Fi allocator snapshots ranged from 203,296 to 203,568 free bytes. They cannot be compared directly to ESP-IDF heap figures. The last status reported 44,626 received bytes, 13,181 transmitted bytes, a maximum loop gap of 77 ms and zero allocations counted by the Blood heap instrument. These are status snapshots, not a power profile or leak test.

## Acknowledged, completed, filmed

| Trigger | Frames | Target | Board elapsed | First logged frame → off | Max slip | Later status call |
|---|---:|---:|---:|---:|---:|---:|
| Chat · callsign | 6 | 8,000 ms | 8,006 ms | 8,003 ms | 3 ms | 17 |
| Chat · custom | 4 | 1,200 ms | 1,205 ms | 1,201 ms | 3 ms | 19 |
| BOOT · 1 | 6 | 8,000 ms | 8,004 ms | 8,004 ms | 1 ms | 21 |
| BOOT · 2 | 6 | 8,000 ms | 8,003 ms | 8,002 ms | 1 ms | 24 |

The callsign goes red, blue, orange/green, green/orange, orange/green, green/orange, then clear. The custom message swaps cyan and magenta twice (250/350 ms). One message starts a pattern, not one per colour. BOOT starts the same callsign locally. These runs agree on frame order, source, off markers, completion counters, idle state, and both pixels clear. Device elapsed includes starting the player; frame markers follow hardware output.

CLI start to the first USB frame was approximately 1,658 ms for the callsign and 1,776 ms for custom. CLI acknowledgements took 1,700.789 and 1,824.384 ms. The board had already started playing by the time the CLI printed each acknowledgement. These include process startup, not time spent thinking in chat or measured photon latency.

**Camera evidence.** A private 472-frame, 30 fps clip captured a button press, a red phase, both blue, alternating bright pairs, and both eyes off. The thumb partly obscures the first transition. Zero-based frame 134 to 374 spans 240 intervals, or **8.000 s**. Timing and order agree with the second button run to within one camera frame; the clocks were not synchronized. Index 178 straddles a colour change. The labels in [camera.csv](hardware10/camera.csv) describe appearance, not calibrated colour. Chip markers give programmed RGB. With USB down, green appears on the viewer’s left in the first split. The protocol's left/right fields name wire indices 0/1, not camera sides. A separate blue indicator remains lit. No footage is distributed.

## Did it improve?

- **Footprint: yes, for the tested build.** 790,368 vs 1,392,032 bytes: 601,664 fewer (43.222%). 745,632 bytes remain inside the same 1,536,000-byte app slot. This does not measure total flash or isolate the effect of programming language. Stock has a broader command surface.
- **Response speed: not established.** Six fresh-process status calls per build. Stock median 1,665.318 ms (1,601.971–1,794.400) vs native 1,694.986 ms (1,654.554–1,991.651). Difference +29.668 ms; the ranges overlap. No cold-start, battery or throughput win was measured.
- **Matched cue experiment: separate.** The historical C/Blood hybrid used 16 more app bytes and 4.30% more cycles in the matched cue loop. That is not a benchmark of the native networking stack.
- **Connection durability: partial.** Later, separate hardware checks verified a [cold boot](runtime-boundary.md#keep-the-evidence-separate) and [one managed Wi-Fi reconnect](wifi-reconnect.md) without a reboot. Neither is an endurance test. The client uses unencrypted WebSockets on a trusted same-subnet LAN. Client signing is not transport security.

## Data and scope

[235 redacted events](hardware10/events.jsonl) · [22 programmed frames](hardware10/frames.csv) · [7 optical edges](hardware10/camera.csv) · [Checksums](hardware10/SHA256SUMS). USB and CLI `ms` clocks restart for each capture. Compare absolute timestamps or the relevant board clock. Native timings in the cross-build CSV use the common microsecond column but have millisecond precision. The 41 host tests and 32 isolated Gateway replies are not added to hardware totals.

For the original local bench, `python3 blood-node/tools/hardware_report.py` verifies the preserved measurements against the pinned artifacts and original receipts without contacting hardware. It needs the prepared bench environment, not included in the public candidate. For the exported set alone, run `sha256sum -c SHA256SUMS` from this report’s data folder.

