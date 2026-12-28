![openclaw-esp-blood: one message, two eyes, eight seconds](assets/banner.svg)

# openclaw-esp-blood

**Tap BOOT or send one OpenClaw command.** A Blue Eyes ESP32-C6 plays an eight-second light show, timing every change itself. Our **native10** node connects over real Wi-Fi, opens a WebSocket and signs in. The board runs without the stock C OpenClaw app, FreeRTOS or lwIP.

Thanks to [@nskier’s blood-esp](https://github.com/nskier/blood-esp/tree/39098ca5f6d9c5b92ae1b49b77b263cda110ee06) for the compiler tools, hardware support and Blood TCP/IP stack. The [echo example](https://github.com/nskier/blood-esp/blob/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/examples/wifi_echo/main.blood) listens for a call. [Our client](#from-echo-server-to-connected-device) makes one.

[Build native10](BUILD.md) · [Hardware report](blood-node/docs/hardware10.md) · [Try the command format offline](#try-the-command-format-without-hardware) · [Flowchart (PDF)](blood-node/docs/blue-eyes-native.pdf) · [People and tools](#credit-and-licence)

<a name="three-variants"></a>
## Three ways to use Blood on the ESP32-C6

| I want to… | Start here | What ran |
| --- | --- | --- |
| **Use real Wi-Fi** | [native10 · hardware](BUILD.md) | [25/25 replies](#on-the-physical-board), four light shows and a [reconnect](blood-node/docs/wifi-reconnect.md). **46.4%** of linked code in Blood-named functions. |
| **Try more Blood below the app** | [native16 · offline lab](candidates/native16/README.md) | Blood decodes the clock setting and manages two settings slots. **46.7%** by the same measure. Storage is simulated. **Never flash it.** |
| **Run without a C runtime** | [Flight + Duet · hardware proof][pair] | A separate Blood loader and two peers on one core. **100%** of the pair’s instruction bytes traced to Blood. PING and PONG crossed RAM, **not Wi-Fi**. |

**Both node apps are 100% Blood source** (23/23 and 26/26 implementation files). The percentages in the first two rows count named functions, not exact language shares. Both builds still link C services, assembly startup and Espressif libraries. [See the byte counts and calls](blood-node/docs/runtime-boundary.md#how-much-is-blood).

**Only native10 ran over Wi-Fi.** It uses the ESP-IDF bootloader, not Flight. [Compare the three layers][compare] or try the [USB-only preflight][usb] with the existing bootloader.

> **Experimental, source-only.** The Wi-Fi result used a Reil Industrial Blue Eyes ESP32-C6FH4 with 4 MiB flash. No pre-paired binary, general-purpose installer or official OpenClaw distribution is provided.

[pair]: https://github.com/DonnieFi/esp-blood/blob/93e3d739392afc06bf8688ad104c60afa21d2ec8/docs/firstlight/physical-pair.md
[compare]: https://github.com/DonnieFi/esp-blood/blob/93e3d739392afc06bf8688ad104c60afa21d2ec8/docs/variants.md
[usb]: https://github.com/DonnieFi/esp-blood/blob/93e3d739392afc06bf8688ad104c60afa21d2ec8/README.md#what-runs-on-the-board

## From echo server to connected device

The upstream example already supports DHCP, reconnects and a persistent boot counter. It listens on TCP port 7 and echoes incoming bytes. We extended that stack:

1. The C6 **opens the connection** with [`NetStack.dial()`](blood-node/net/overlay/stack.blood#L83). It does not wait for an incoming TCP client.
2. The [session loop](blood-node/app/gateway.blood) upgrades to WebSocket, [signs the login challenge](blood-node/core/auth.blood#L65) and saves the approved session for reconnects.
3. The [dispatcher](blood-node/core/commands.blood#L152) handles six commands. A single write starts an [eight-second program](blood-node/core/pattern.blood#L55) that the board plays through [its pixel driver](blood-node/led/lamps.blood#L108).

This is an outbound client and a device application, not a new Wi-Fi driver. The **application** is Blood; the complete firmware is not.

## What is actually Blood?

| Layer | What runs there |
|---|---|
| Node application | [Blood](blood-node/app/): setup, Wi-Fi orchestration, Gateway session and event loop. [Command logic](blood-node/core/) handles signed login, dispatch, duplicate writes and playback. |
| Above the radio | Blood: [network overlay](blood-node/net/), [WebSocket client](blood-node/ws/) and [bounded stream decoder](blood-node/stream/). |
| Two eyes and a button | [Blood](blood-node/led/): direct RMT output on GPIO8 for two SK6812-EC20 pixels, GPIO9 button input. |
| Underneath | The board retains its ESP-IDF bootloader. [blood-esp](https://github.com/nskier/blood-esp/tree/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/compiler/wifi_rt) supplies assembly startup and C services for clocks, scheduling, flash and Wi-Fi integration. Espressif supplies precompiled radio libraries. |

The native10 application runs bare-metal **without the stock C OpenClaw node, FreeRTOS or lwIP**. That is not the same as a binary made entirely of Blood. Python and shell tools build, check and format messages on a computer; they are not a USB relay. The Gateway still runs off-board.

### Inspect the linked application

The [full symbol table](symbols.txt) comes from the same native10 ELF used for the hardware run. Search for `blood$eyes_eyes.invoke` (command dispatch), `blood$lamps_lamps.pair` (pixels) and `blood$blood_net_blood_net.NetStack.dial` (outbound TCP). [Check the hashes](BUILD.md#verify-the-symbol-table) or [see how many bytes came from each link input](blood-node/docs/runtime-boundary.md#what-the-linker-included).

## The callsign

| Time | Pixel 0 | Pixel 1 |
|---:|---|---|
| 0.00 s | Red | Red |
| 1.50 s | Blue | Blue |
| 3.00 s | Orange | Green |
| 4.25 s | Green | Orange |
| 5.50 s | Orange | Green |
| 6.75 s | Green | Orange |
| 8.00 s | Off | Off |

Pixel numbers are wire order. With USB down in the filmed run, green appeared on the viewer’s left in the first split. The **right button is BOOT**, the left is RESET. Tap BOOT after startup; do not hold it during reset.

### Try the command format without hardware

```sh
python3 blood-node/chat/eyes.py callsign
python3 blood-node/chat/eyes.py custom '006060/600060@250' '600060/006060@350' --repeat 2
```

The [formatter](blood-node/chat/README.md) only prints JSON. The first command prints:

```json
{"pin":8,"level":0,"waveform":"blue-eyes-v1"}
```

On an approved, connected node, send that object once as the parameters of `gpio.write`. An `accepted` reply is not proof of completion. Check `device.status` afterward for the expected completion and frame deltas, both pixels off and no new faults. Never blindly replay a write after a timeout.

The other commands are `device.info`, `wifi.status`, `gpio.mode` and `gpio.read`. Pin ownership is fixed. A custom show accepts 1–24 steps, at least 200 ms each, 1–12 repeats and at most 30 seconds in total. Each step supplies two RGB colours and a hold time.

## On the physical board

**25/25 Gateway replies. Four completed shows. 22 frames. Zero reported LED faults.** Two writes started a callsign and custom show; two BOOT presses ran the callsign again. The other requests were not LED plays.

| Same board · 27 Dec 2026 | Stock v1.4.1 | Native Blood · native10 |
|---|---:|---:|
| App bytes | 1,392,032 | 790,368 |
| Space left in the same app slot | 143,968 B | 745,632 B |
| Median CLI status time, 6 samples each | 1,665.318 ms | 1,694.986 ms |
| Observed CLI range | 1,601.971–1,794.400 ms | 1,654.554–1,991.651 ms |

**43.2% fewer application bytes** in this comparison. The node has a narrower feature set than stock. Response ranges overlap; six CLI samples including process startup do not establish a speedup, equal performance or a language-level advantage.

The remote callsign took 8.006 s; the custom swap took 1.205 s. Two local runs took 8.004 s and 8.003 s. A 30 fps recording of a button run showed 240 frame intervals from red to off. [Measurements](blood-node/docs/hardware10/report.json) · [All six builds](blood-node/docs/hardware10/comparison.csv) · [Frame markers](blood-node/docs/hardware10/frames.csv) · [Optical timing](blood-node/docs/hardware10/camera.csv)

### Reboots and recovery

- **Cold boot:** The saved Gateway session was ready at 4.647 seconds of board uptime. [11/11 post-boot calls](blood-node/docs/runtime-boundary.md#keep-the-evidence-separate) succeeded, separate from the 25-call run above.
- **Wi-Fi reconnect:** Blue Eyes [rejoined without rebooting](blood-node/docs/wifi-reconnect.md). The Gateway recorded a new connection 4.652 seconds after a single managed client reconnect was requested. The board opened a new authenticated session using its saved pairing.
- **Backup:** Two independent reads of all 4,194,304 bytes matched byte for byte and by SHA-256. The installed bootloader, partition table and 790,368-byte native10 application matched their reference builds. The board reconnected after a manual reset without re-pairing. No restore was attempted.
- **Recovery rehearsal:** The [offline model](recovery/README.md#in-memory-interruption-rehearsal) checked 193 sector boundaries and 772 interrupted restores in RAM. The last sector contains **160 bytes beyond the application**. Comparing only the app would miss damage there.

**Still unverified:** a physical restore, recovery after a sustained outage, and overnight endurance. Raw backups contain secrets and are not distributed.

## Build and check

See [the build guide](BUILD.md) for the pinned compiler, source dependencies, app hash and offline tests. Both the application image and its source manifest were checked against the original hardware build. The 41 host tests and 32 isolated Gateway replies are separate from the hardware totals.

**Network limits:** WPA2-PSK, DHCP and a same-subnet IPv4 Gateway on an isolated, trusted LAN. The signed challenge authenticates the client. It does not encrypt the plain WebSocket or establish server identity. Keep bearer tokens, device keys, radio credentials, raw flash and logs private. Never expose this build directly to the internet.

The operator tooling for the original setup was tied to one bench and is intentionally excluded.

## Offline candidates

[Offline preview](blood-node/docs/blue-eyes-native.html) · [Six-build comparison (PDF)](blood-node/docs/blue-eyes-comparison.pdf) · [Synthetic recovery checks](recovery/README.md)

The measurements above are for **native10**, not these separate experiments.
[Native13](candidates/native13/README.md) tests lease renewal and rebinding.
[Native14](candidates/native14/README.md) combines it with acknowledged LED clearing,
fault lockout and recovery. [Native15](candidates/native15/README.md) moves the
driver's CPU-frequency decoder from C into Blood. [Native16](candidates/native16/README.md)
links the Blood A/B store into the node against **simulated raw media only**.
Never flash it. None of these changes the physical native10 baseline.

## Credit and licence

Thank you to the people who made these experiments possible:

- **[@nskier](https://github.com/nskier)** built [blood-esp](https://github.com/nskier/blood-esp/tree/39098ca5f6d9c5b92ae1b49b77b263cda110ee06), our starting point for the RV32 toolchain, runtime and network stack. The [modified network overlay](blood-node/net/README.md) retains its [MIT notice](blood-node/net/LICENSE.blood-esp).
- **[Anomaly (@anomalyco)](https://github.com/anomalyco)** and contributors built [Blood](https://github.com/anomalyco/blood), the language and compiler, and [Tear](https://github.com/anomalyco/tear), which we use for property tests.
- **[Vincent Koc (@vincentkoc)](https://github.com/vincentkoc)** created [Blood Anything](https://github.com/vincentkoc/blood-anything). We used [version 0.3.0](https://github.com/vincentkoc/blood-anything/releases/tag/v0.3.0) to help port the [cue selector](firmware/cues/eyes.c) and an [adapted hexadecimal helper](blood-node/port/README.md), not the entire node. Those C files are reference inputs.
- **[@morluto](https://github.com/morluto)** and contributors built [REA (Reverse Engineer Anything)](https://github.com/morluto/rea). We used [REA 7.1.0](https://github.com/morluto/rea/tree/322824cfdf4614285091d56943686a63168a056d) to inspect the linked ELF and a synthetic flash layout.
- **[OpenClaw’s ESP node v1.4.1](https://github.com/openclaw/esp-openclaw-node/tree/v1.4.1)** provided the baseline for the [same-board comparison](#on-the-physical-board).

[MIT](LICENSE) applies to original work. The adapted OpenClaw helper retains its [Apache-2.0 terms](blood-node/port/LICENSE.stock). External tools and radio libraries retain their own terms; they are not redistributed here.
