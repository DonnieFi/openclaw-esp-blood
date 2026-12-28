# native15 · one fewer C runtime dependency

This is a staged, offline [native14](../native14/README.md) variant. The
EC20 driver's reset wait no longer calls `esp_cpu_freq_mhz`. Two ordered,
volatile register reads feed the [Blood decoder](clock.blood), adapted
from [blood-esp at 39098ca5](https://github.com/nskier/blood-esp/blob/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/compiler/wifi_rt/blood_rt_wifi.c#L164)
([MIT notice](../../blood-node/net/LICENSE.blood-esp)). This code reads
clock settings; it never changes them.

## Evidence and limits

| Matched builds | native14 | native15 |
| --- | ---: | ---: |
| Distinct application `esp_*` / `wifi_*` imports before optimization | 18 | 17 |
| Linked `esp_cpu_freq_mhz` | yes | no |
| `.iram1.text` bytes | 63,080 | 63,016 |
| `.flash.text` bytes | 632,800 | 632,856 |
| Packed 4 MiB-target application bytes | 791,888 | 791,888 |

Compare the declaration sets in the generated RV32 application shards
(not the platform IR). The only removed name is the decoder. The input
`blood_rt_wifi.ll`, `flash_store.o` and `start_wifi.o` match. The optimized
`lamps.low_wait` contains the decoder and volatile loads from PCR SYSCLK
and CPU_FREQ, not a call to the old function. There is no size or speed claim.

This keeps the existing behavior: wait for **280 × integer MHz** cycles,
with wrapping subtraction, an invalid-frequency guard and a million-poll
limit. Fractional MHz round down. At a hypothetical 160/3 MHz, 14,840
cycles take 278.25 µs, not 280. The separate RMT latch symbol nominally
lasts 280 µs at 10 MHz. Neither is a physical timing measurement.

C-based register and cycle primitives remain, as do platform clock setup,
scheduling, storage, radio integration, assembly startup, ROM services and
vendor libraries. **Not a C-free runtime or a board test.**

## Reproduce offline

Follow [native14](../native14/README.md) to obtain a verified reference
build, here called `OLD`. Use the same pinned tools and inputs.

```sh
ROOT=$(bash candidates/native15/stage.sh)
# Supply verified local radio inputs under ROOT, as for native14.
(cd "$ROOT" && bash blood-node/tools/build.sh native15)
python3 candidates/native15/clock_compare.py \
    "$OLD/.local/native/native14/native14.elf" \
    "$ROOT/.local/native/native15/native15.elf"
```

Use Python with Unicorn and pyelftools, assertions enabled, and trusted
unstripped ELFs. The test executes both linked RV32 wait functions over
4 selectors × 2 force settings × 256 active divisors. It checks the two
32-bit PCR reads in order, no cycle reads on zero MHz, and a wrapped
counter one cycle short and exactly at the threshold otherwise. It models
register values, not real oscillator behavior.

Two fresh builds matched all 47 manifest entries, ELF and application.
The original builder passed 47 + 2 host checks. 15 targeted network checks
overlap. Local RV32 evidence: 2,048/2,048 clock cases, [strict replay](../native14/strict_replay.py)
on first and saved logins (6 + 6 replies), early STOP fault, final-clear
retry and lockout, and four lease scenarios. The extra signed replay and
fault checks need the external EC20 rig, not a physical device.

- ELF SHA-256: `6edb5b725d0f381ed2236a764bca0357a9ca39a0f097f4d5008fb120a6aa98ca`
- App SHA-256: `7e698923289c1679cecf8c281c3d415bb457f90262a7ebd6b5ac088c0dd091ab`
