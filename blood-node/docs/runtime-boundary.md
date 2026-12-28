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

## How much is Blood?

The first measure counts implementation files in the node workspace, including the prepared network package but excluding tests and package manifests. The second measures the size of **Blood-named functions in the linked application**. These figures describe different things.

| Build | Blood app files | Bytes in `blood$` functions | All executable bytes | Named coverage |
| --- | ---: | ---: | ---: | ---: |
| [native10](hardware10.md) · board | 23 / 23 | 322,274 | 694,468 | **46.4%** |
| [native16](../../candidates/native16/README.md) · offline | 26 / 26 | 326,440 | 698,568 | **46.7%** |

Count non-empty function symbols beginning with the literal prefix `blood$` inside allocated executable sections. Check the ranges for overlap before summing them. We checked the ELF symbol sizes against `llvm-nm -S --defined-only`. The denominator includes the vendor libraries but excludes ROM, the separate second stage, app data and packaging. Optimization can inline C into a Blood function or give a Blood entry another name. **The remainder is not a count of C bytes.**

## What the linker included

The driver is **not all in ROM**. In the [hardware build](hardware10.md), `esp_wifi_start` and `esp_wifi_connect_internal` are in flash-mapped code from `libnet80211.a`. The startup and interrupt table come from `start_wifi.o`.

| Link input in executable sections | native10 | native16 |
| --- | ---: | ---: |
| Application object · Blood and C optimized together | 327,856 | 331,954 |
| Seven Espressif package archives, including support code | 345,106 | 345,106 |
| `wifi_osi.o`, `wifi_phy_c6.o`, `flash_store.o` · separately compiled C | 20,534 | 20,534 |
| `start_wifi.o` · assembly | 970 | 970 |
| Section padding | 2 | 4 |
| **Total bytes** | **694,468** | **698,568** |

Of the twelve input archives, seven contributed executable bytes: `libnet80211`, `libpp`, `libwpa_supplicant`, `libphy`, `libprintf`, `libcore` and `libmesh`. **The separately linked C, assembly and archive totals did not shrink in native16.** Its added Blood code tests a clock decoder and settings policy on simulated media. It does not remove the hardware driver.

Even setting aside the vendor package, 21,504 bytes come from separate C and assembly objects. The compiler [also merges C](https://github.com/nskier/blood-esp/blob/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/compiler/ir_pipeline/retarget_rv32.py#L1428-L1455) into the app object. For native10 these figures cover `.flash.text` (631,388 bytes) and `.iram1.text` (63,080 bytes), not the 790,368-byte packed app or a trace of what executed.

### Calls across the object boundary

Run `llvm-nm -u` on the **application object before final linking**, not just the ELF. Both objects referenced the same 17 outside names:

- **5 in factory ROM:** `ets_delay_us`, `ets_printf`, `uart_tx_flush`, `memcpy` and `memset`.
- **12 in the linked C services:** `wifi_flash_load`, `wifi_flash_save`, `wifi_hw_random32`, `wifi_rt_free_heap`, `wifi_rt_get_mac`, `wifi_rt_init_sta`, `wifi_rt_now_ms`, `wifi_rt_poll_reconnect`, `wifi_rt_poll_rx`, `wifi_rt_send_tx`, `wifi_rt_status` and `wifi_rt_yield`.

Both final ELFs have **zero unresolved names** because the linker found the destinations. That does not mean zero dependencies. The 17 count excludes references from the other objects and archives. It counts names, not call sites, calls executed or features used. In particular, linked flash functions do not establish that native16 writes real flash.

These are separate from [Flight + Duet’s static call check](https://github.com/DonnieFi/esp-blood/blob/93e3d739392afc06bf8688ad104c60afa21d2ec8/docs/firstlight/physical-pair.md#calls-and-libraries). The same names `memcpy` and `memset` in that program resolve to Blood code, not ROM.

### Check the counts

To check the numbers, use the [retained objects from native10](../../BUILD.md) or a [staged native16 build](../../candidates/native16/README.md). Repeat the [pinned LLD link](https://github.com/nskier/blood-esp/blob/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/compiler/ir_pipeline/retarget_rv32.py#L1635-L1674) with the same input order and 148 KiB stack, a fresh output path and a map option such as `-Map=native10.map`. Compare the new ELF byte for byte with its original before summing the input section sizes inside the two executable ranges. Group archive members by archive; do not count symbols or output sections again.

Both relinks matched their respective ELFs. The native10 repack also matched the [original app](../../BUILD.md#verify-the-symbol-table). Keep maps local: they contain build paths.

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
