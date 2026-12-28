"""Read-only, offline native10 capture checks. No device or firmware operations."""
import hashlib
import os
import re
import resource
import stat
import struct
import sys
import zlib

SIZE = 4 * 1024 * 1024
SECTOR = 4096
APP = 0x10000
APP_BYTES = 790368
APP_LIMIT = 0x187000
APP_END = APP + APP_BYTES
SECTOR_END = (APP_END + SECTOR - 1) // SECTOR * SECTOR
SLOT_BYTES = 16384
SLOTS = (0x3E0000, 0x3E4000)

# Pinned C6 loader/table build, plus the native10 hardware application.
PINS = (
    (0, 22064, "6720af6312e64cbccd35fbfff3c37ee774d3d3bc358dfc9be467e3cef95fdbd0"),
    (0x8000, 3072, "5295e8c42d6fb5f95e4e8a185932c6191d27cfc5078322475347e40e71af815a"),
    (APP, APP_BYTES, "0b1d2553d981179a46b5d53c9dfcc9a6eb1e684e84a1937abc0fa045756fafe5"),
)


class Stop(ValueError):
    """Only fixed, non-sensitive reason strings belong here."""


def require(ok, reason):
    if not ok:
        raise Stop(reason)


def persisted_shape(p):
    """Only the two durable kinds, with no residual token padding."""
    local = (p[8] == 10 or (p[8] == 172 and 16 <= p[9] <= 31)
             or p[8:10] == bytes((192, 168)))
    n = p[6]
    token_ok = (p[7] == 0 and n == 0) or (
        p[7] == 2 and 1 <= n <= 192
        and re.fullmatch(rb"[A-Za-z0-9_.:=-]+", p[144:144 + n]) is not None)
    return (p[:4] == b"BE01" and 1 <= p[4] <= 32 and 8 <= p[5] <= 63
            and local and p[11] not in (0, 255)
            and any(p[12:14]) and len(set(p[16:48])) > 1
            and token_ok and not any(p[144 + n:]))


def check_slots(image):
    records = {}
    for start in SLOTS:
        slot = image[start:start + SLOT_BYTES]
        if slot == b"\xff" * SLOT_BYTES:
            continue
        magic, seq, n, crc = struct.unpack_from("<4I", slot)
        require(magic == 0x42435356 and 0 < seq < 0xffffffff and n == 336,
                "unrecognized settings header")
        payload = slot[16:16 + n]
        require(zlib.crc32(payload) == crc, "damaged settings record")
        require(persisted_shape(payload), "unexpected stored profile")
        require(seq not in records, "ambiguous settings order")
        records[seq] = payload

    require(records, "missing settings")
    # A clean rotation has adjacent generations. Header sequence is NOT CRC-covered.
    # Stop on wrap: native10 compares numerically, the Blood probe uses serial order.
    seq = max(records)
    require(seq < 0xfffffffe, "next save would wrap")
    current = records[seq]
    require(current[7] == 2, "no saved-session structure")
    if len(records) == 2:
        require(seq - min(records) == 1, "uncertain settings order")
        old = records[min(records)]
        # Native10 rotates tokens, not the stored identity or network profile.
        require(old[:6] == current[:6] and old[8:144] == current[8:144],
                "inconsistent stored profiles")


def identical(a, b):
    require(len(a) == len(b) == SIZE, "expected complete 4 MiB snapshots")
    require(hashlib.sha256(a).digest() == hashlib.sha256(b).digest() and a == b,
            "snapshots differ")


def verify(a, b, restored=None):
    identical(a, b)
    for offset, length, expected in PINS:
        require(hashlib.sha256(a[offset:offset + length]).hexdigest() == expected,
                "unrecognized loader, partition table or native10 app")
    check_slots(a)
    if restored is not None:
        identical(a, restored)


def read_capture(path, seen):
    return read_regular(path, SIZE, seen)


def read_regular(path, size, seen):
    # Linux: first obtain a path handle without activating a device or blocking
    # on a FIFO. Reopen only the same proved regular file, not the pathname.
    fd = os.open(path, os.O_PATH | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_size == size,
                "expected a regular file of the exact required size")
        key = info.st_dev, info.st_ino
        require(key not in seen, "reused file; require separate captures")
        seen.add(key)
        with open(f"/proc/self/fd/{fd}", "rb") as source:
            data = source.read(size + 1)
        after = os.fstat(fd)
        require(len(data) == size and info.st_size == after.st_size
                and info.st_mtime_ns == after.st_mtime_ns
                and info.st_ctime_ns == after.st_ctime_ns, "capture changed during read")
        return data
    finally:
        os.close(fd)


def main(paths):
    if len(paths) not in (2, 3):
        print("usage: python3 -B check.py READ_A READ_B [RESTORED_READ]", file=sys.stderr)
        return 2
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        seen = set()
        verify(*(read_capture(path, seen) for path in paths))
    except Stop as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, AttributeError):
        print("STOP: cannot safely read input on this host", file=sys.stderr)
        return 1
    scope = "capture pair" if len(paths) == 2 else "capture pair and restored readback"
    print(f"MATCH: {scope}; pinned native10 and saved-session structure only.")
    print(f"Baseline sectors [{APP:#x}, {SECTOR_END:#x}); {SECTOR_END - APP_END} tail bytes.")
    print("No device identity, boot, restore procedure or physical safety verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
