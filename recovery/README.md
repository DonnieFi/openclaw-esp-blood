# Native10 recovery evidence · offline only

This is a **file comparison**, not an installer or a hardware go-ahead.
The checker reads existing files only. It does not open a serial port,
use the network or write to flash. The synthetic suite creates temporary
local files and a FIFO. Run it from the repository root on Linux with
Python 3.10 or newer:

```sh
python3 -B recovery/test_check.py
```

The suite uses generated settings and blank media, never a real profile.
For a separately authorized private bench session, the interface is
`python3 -B recovery/check.py READ_A READ_B [RESTORED_READ]`. These are
existing, complete local files, not devices. Each must be a different regular
file, not a symlink, hardlink to a previous input, stream or device. The
checker uses Linux path handles and procfs to read the validated inodes.
Keep sensitive captures outside any repository on protected local storage.
Do not upload them, include them in test fixtures or enable core dumps.

## Meaning of a match

- Two snapshots have exactly 4,194,304 bytes each, identical SHA-256
  and identical bytes. The optional third file must also match **every byte**.
  The checker prints neither hashes nor paths, IDs, profile contents or
  addresses from settings. Exit status: 0 match, 1 stop, 2 usage.
- This one reference requires the [saved C6 loader and table](https://github.com/DonnieFi/esp-blood/blob/1f533115703201355c5860bd2fec6cb06e478151/tests/loader_reference.py)
  at offsets 0 and 0x8000, and the [known native10 app](../BUILD.md)
  at 0x10000. Exact digest pins are used instead of a general image parser.
  Even another legitimate build or a modified loading header is a stop.
- The factory slot ends at 0x187000, **not** 0x190000. Native10 occupies
  [0x10000, 0xd0f60). It touches 193 whole or partial 4 KiB sectors.
  The last **160 bytes** of [0x10000, 0xd1000) are outside the image.
  Never assume those bytes, or unused flash elsewhere, are erased.
  This is the baseline footprint, not permission to change any sector.
- The two 16 KiB settings regions at 0x3e0000 and 0x3e4000 are specific
  to the [pinned runtime](https://github.com/nskier/blood-esp/blob/39098ca5f6d9c5b92ae1b49b77b263cda110ee06/compiler/wifi_rt/flash_store.c),
  not partitions inferred from the factory entry. Each must be erased or
  contain the recognized header, length and payload CRC. The newest record
  must have a saved session's [structure](../blood-node/app/settings.blood).
  Unlike normal boot, this check requires a structurally valid fallback
  when present, the same identity and network fields, only persistent kinds
  (0 or 2) and zero unused token bytes. It refuses equal, nonadjacent and
  wrapping generations, including 0xfffffffe: the next save would wrap to 1
  while the C loader would still select the larger number.

The CRC covers the payload, **not** the generation. Even adjacent numbers
cannot establish chronology: a one-bit change from 3 to 1 can make record
2 look newer. A match says what the current numeric loader would select,
not which record was last written. Treat the whole file as sensitive even
on a match; the checker cannot establish that the media is free of secrets.

A match cannot prove independent acquisition (a copy is still a different file),
freshness, identity, valid credentials, live security settings, bootability,
power-loss behavior or a working restore path. In particular, two copies of
the wrong board can agree. Verify those separately with an operator. A stop
is a reason to investigate, **not** a reason to replace a pin or erase data.
Simulator-only native16 is not a hardware target.

## In-memory interruption rehearsal

Run from the repository root with Python 3.10+ on Linux. Supply **only**
the three pinned build products, not a device, capture or combined image:

```sh
python3 -B recovery/rehearse.py "$LOADER_BIN" "$TABLE_BIN" .local/native/native10/blue-4m.bin
```

The first two arguments are the 22,064-byte loader and 3,072-byte partition
table referenced above. Inputs must match the sizes and SHA-256 values in
[check.py](check.py). The rehearsal needs no real settings. It builds a
synthetic 4 MiB reference in RAM with generated profiles and a nonblank
160-byte tail; it never writes that reference, damaged data or a restore file.

- Invert each successive sector in memory. At **193** boundaries, reject
  the resulting mismatch and recover a separate copy from the saved sectors.
- On the reverse trip, interrupt each sector after 0, 1, 256 and 4,095
  bytes have been put back following a modeled erase. Each of the **772**
  incomplete states must fail comparison before a fresh recovery attempt.
- Check the final app byte and both tail endpoints. A one-byte tail change
  passes an app-only comparison but fails full readback. Changes at **10**
  protected offsets, including both settings slots, must block recovery.

The model checks the exact interrupted footprint before each attempt,
then requires full 4 MiB equality after recovery. It assumes the
original reference remains intact and accessible, and that nothing else
changes. It does not simulate boot, flash physics, reset timing, device
security, storage wear, or availability of a recovery transport. **A
passing rehearsal is not a tested backup or permission to flash.**
