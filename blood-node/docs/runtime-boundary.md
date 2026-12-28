# native10: where Blood ends

The retained ESP-IDF bootloader is separate from the app. The pinned blood-esp
assembly/C runtime starts the C6 and provides low-level services; Espressif's
precompiled libraries implement the radio. The [builder](../tools/build.sh)
selects [`blue.main`](../app/main.blood) as the Blood entry point. The OpenClaw
Gateway runs off-board. Neither the stock C node nor a host relay runs this loop.

| Blood responsibility | Boundary on the C6 |
|---|---|
| [Board](../app/board.blood): check the active clock profile and service USB setup/markers | `blue.Radio` uses `esp_mmio_read32` / `esp_mmio_write32` for registers and `esp_delay_us` for delays. |
| [Settings](../app/settings.blood): validate the profile, persist and check the saved session, initiate association | `esp_flash_load` / `esp_flash_save` provide storage. `wifi_rt_init_sta`, `wifi_rt_status` and `wifi_rt_poll_reconnect` handle station state. |
| [Frames](../app/board.blood) implements `blood_net.FrameDev`; [Blood networking](../net/README.md) handles DHCP, ARP, IPv4 and outbound TCP | `wifi_rt_get_mac`, `wifi_rt_poll_rx` and `wifi_rt_send_tx` supply the MAC and raw frame I/O. |
| [Gateway loop](../app/gateway.blood): [WebSocket](../ws/), [stream decoding](../stream/), [signed challenge](../core/auth.blood) via `std.crypto`, [dispatch](../core/commands.blood) and duplicate suppression | `wifi_hw_random32`, `wifi_rt_now_ms` and `wifi_rt_yield` provide randomness, time and scheduling. `wifi_rt_free_heap` and `wifi_rt_blood_heap_allocs` are distinct telemetry counters. |
| [Player](../core/pattern.blood) schedules frames; [lamps](../led/lamps.blood) samples GPIO9 and programs GPIO8 RMT symbols for both eyes | `lamps.Reg` shares the two MMIO bindings and adds `esp_read_cycles` and `esp_cpu_freq_mhz`. Driver success is not optical feedback. |

These are source-level extern bindings, not a count of linker symbols.
[Check the linked image](../../BUILD.md#verify-the-symbol-table) separately.

## What the linker included

The Wi-Fi driver is **not all in ROM**. In the [hardware build](hardware10.md),
`esp_wifi_start` and `esp_wifi_connect_internal` are in the application’s
flash-mapped code from `libnet80211.a`. The interrupt table and startup come
from `start_wifi.o`. The ESP-IDF second stage is separate from this app.

| Link input | Bytes in executable sections |
| --- | ---: |
| `native10.o` — Blood and C runtime code, optimized together | 327,856 |
| Seven archives from the Espressif package, including support code | 345,106 |
| `wifi_osi.o`, `wifi_phy_c6.o`, `flash_store.o` — separately compiled C | 20,534 |
| `start_wifi.o` — assembly | 970 |
| Section padding | 2 |
| **Total** | **694,468** |

These are static contributions to `.flash.text` (631,388 bytes) and
`.iram1.text` (63,080 bytes), **not** the 790,368-byte packed app or a
trace of what executed. Even setting the whole vendor package aside,
21,504 bytes come from separate C and assembly objects. The compiler
[also merges C](https://github.com/nskier/blood-esp/blob/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/compiler/ir_pipeline/retarget_rv32.py#L1428-L1455)
into `native10.o`, so its size is not a count of Blood bytes.

To check the numbers, use the [retained objects from native10](../../BUILD.md)
and repeat the [pinned LLD link](https://github.com/nskier/blood-esp/blob/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/compiler/ir_pipeline/retarget_rv32.py#L1635-L1674)
with the same input order and 148 KiB stack, a fresh output path and
`-Map=native10.map`. Compare the new ELF byte for byte with the original
before summing the input section sizes inside the two ranges above.
Group archive members by archive; do not count symbols or output sections
again. The relink matched both the [original ELF and repacked app](../../BUILD.md#verify-the-symbol-table).
Keep the map local: it contains build paths.

## Keep the evidence separate

- [Original hardware run](hardware10.md): **25/25** Gateway replies, two remote
  writes plus two BOOT plays, 22 programmed frames. Its durability caveat
  describes what was known at that time.
- **Later physical reconnect** (redacted native10 cold10 report, 27 Dec 2026):
  **11/11** post-boot calls under the same paired identity without reprovisioning.
  One write completed in 8.008 s, six frames, both clear, zero reported faults.
  Session-ready uptime was 4.647 s; the 7.694 s USB-removal-to-Gateway interval
  includes time unplugged. This was not a controlled Wi-Fi outage or soak.
- Host tests, isolated Gateway fixtures and emulator runs are not additional
  hardware calls. Exercising code with modeled peripherals does not verify
  physical boot, radio association, flash persistence or emitted light.

## Two native10 clear-ordering cases

Run `python3 tests/node-guard/run.py` from the repository root with Blood 0.0.25
on `PATH`. The [guard](../../tests/node-guard/guard_tests.blood) runs the real
Player in a temporary native host package outside the firmware source manifest.
It supplies timestamps and driver results, not packets or hardware. **Passing
means the current edge cases reproduced**, not that they were fixed.

[`run`](../app/gateway.blood) calls [`display`](../app/board.blood) before
`Link.pump`. Display samples BOOT, calls `tick`, then for a frame (1) or clear
(2) passes `lamps.pair`'s result to `ack`. Zero means no transaction.
`Link.ingest` can dispatch multiple messages before the next display tick.

1. **Final clear fails.** After one good frame, `tick(due)` zeros both fields
   and returns 2. `ack(2,false)` records a fault, not a completion, but only
   a failed frame (1) schedules a clear. Later ticks return 0. The zeroes
   serialized by `device.status` do not establish that the eyes went dark.
2. **Stop then start in one batch.** `stop()` sets `clear` and drops `active`.
   A distinct callsign write can now pass the busy check. `start` resets
   `clear`; the next tick emits red (1), not off (2).

The [original tests](../core/pattern_tests.blood) cover successful final off
and a failed frame followed by a successful clear. For a future fix, keep off
pending until acknowledged, report unknown or last-confirmed output on failure,
and retry with a bound and a visible fault if exhausted. Reject or defer both
remote and BOOT starts while off is unresolved. Count a normal completion once
only after successful final off; never count cancellation as completion.
