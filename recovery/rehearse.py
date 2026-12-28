"""Rehearse a bounded byte comparison in RAM. No snapshots or devices as input."""
import hashlib
import resource
import sys

import check
from check import APP, APP_END, APP_LIMIT, SECTOR, SECTOR_END, SIZE, require
from test_check import fixture


def reference(paths):
    image = fixture()  # generated records, no real settings
    seen = set()
    for path, (at, length, digest) in zip(paths, check.PINS, strict=True):
        part = check.read_regular(path, length, seen)
        require(hashlib.sha256(part).hexdigest() == digest, "wrong build input")
        image[at:at + length] = part
    # Not all bytes in the last affected sector are part of the application.
    image[APP_END:SECTOR_END] = b"\xa5" * (SECTOR_END - APP_END)
    saved = bytes(image)
    check.verify(saved, image)
    return saved


def recover(saved, damaged):
    """Only the pinned baseline footprint is replaceable in this model."""
    require(len(saved) == len(damaged) == SIZE
            and saved[:APP] == damaged[:APP]
            and saved[SECTOR_END:] == damaged[SECTOR_END:], "outside baseline sectors")
    for at in range(APP, SECTOR_END, SECTOR):
        damaged[at:at + SECTOR] = saved[at:at + SECTOR]
    check.identical(saved, damaged)


def expect_stop(action, reason, *args):
    try:
        action(*args)
    except check.Stop as exc:
        if str(exc) == reason:
            return
        raise
    raise check.Stop("negative control unexpectedly accepted")


def rehearse(saved):
    sectors = range(APP, SECTOR_END, SECTOR)
    require(len(sectors) == 193 and SECTOR_END <= APP_LIMIT and SECTOR_END - APP_END == 160,
            "unexpected baseline range")
    # Invert every byte for deterministic damage, not a second working image.
    changed = saved[APP:SECTOR_END].translate(bytes(range(255, -1, -1)))
    media = bytearray(saved)
    for at in sectors:
        end = at + SECTOR
        media[at:end] = changed[at - APP:end - APP]
        # An earlier dirty sector alone would also fail a whole-file comparison.
        require(media[APP:SECTOR_END] == changed[:end - APP] + saved[end:SECTOR_END],
                "incorrect forward interruption")
        # A forward pass interrupted after this sector. Keep advancing on media;
        # each trial recovers a separate copy, including the very last boundary.
        expect_stop(check.identical, "snapshots differ", saved, media)
        recover(saved, media.copy())

    # Begin again from fully changed media. Interrupt the return to baseline
    # in every sector, including immediately after erasure (zero bytes back).
    cuts = (0, 1, 256, SECTOR - 1)
    for at in sectors:
        end = at + SECTOR
        for n in cuts:
            trial = media.copy()
            trial[at:end] = b"\xff" * SECTOR
            trial[at:at + n] = saved[at:at + n]
            expected = saved[APP:at + n] + b"\xff" * (SECTOR - n) + changed[end - APP:]
            require(trial[APP:SECTOR_END] == expected, "incorrect return interruption")
            expect_stop(check.identical, "snapshots differ", saved, trial)
            recover(saved, trial)
        media[at:end] = saved[at:end]
    check.verify(saved, bytes(media), media)

    # App-only comparison would give a false positive for both tail endpoints.
    for at in (APP_END - 1, APP_END, SECTOR_END - 1):
        trial = bytearray(saved)
        trial[at] ^= 1
        require((trial[APP:APP_END] == saved[APP:APP_END]) == (at >= APP_END),
                "wrong app-only comparison")
        expect_stop(check.verify, "snapshots differ", saved, media, trial)
        recover(saved, trial)

    protected = (0, 0x8000, 0x9000, APP - 1, SECTOR_END, APP_LIMIT - 1, APP_LIMIT,
                 *check.SLOTS, SIZE - 1)
    for at in protected:
        trial = bytearray(saved)
        trial[at] ^= 1
        expect_stop(recover, "outside baseline sectors", saved, trial)
        expect_stop(check.verify, "snapshots differ", saved, media, trial)
    return len(sectors), len(sectors) * len(cuts), len(protected)


def main(paths):
    if len(paths) != len(check.PINS):
        print("usage: python3 -B rehearse.py LOADER TABLE NATIVE10_APP", file=sys.stderr)
        return 2
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        boundaries, partial, protected = rehearse(reference(paths))
    except check.Stop as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, AttributeError):
        print("STOP: cannot safely read build inputs", file=sys.stderr)
        return 1
    print(f"MODEL ONLY: {boundaries} sector boundaries, {partial} interrupted returns, "
          f"3 app/tail edges, {protected} protected offsets passed.")
    print("Synthetic data in RAM. No physical readback, rollback or safety evidence.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
