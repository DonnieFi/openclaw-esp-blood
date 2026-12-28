"""Synthetic cases only. No actual profiles, captures, or hardware required."""
import contextlib
import io
import os
import struct
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import check


def profile(kind=2):
    data = bytearray(336)
    data[:16] = b"BE01" + bytes((3, 8, 4 if kind else 0, kind, 10, 0, 0, 7, 1, 2, 0, 0))
    data[16:48] = bytes(range(32))
    data[48:51] = b"lab"
    data[80:88] = b"testonly"
    if kind:
        data[144:148] = b"demo"
    return data


def fixture():
    image = bytearray(b"\xff" * 4194304)
    put(image, 0x3E0000, 1, profile(0))
    put(image, 0x3E4000, 2, profile())
    return image


def put(image, at, seq, data):
    struct.pack_into("<4I", image, at, 0x42435356, seq, len(data), zlib.crc32(data))
    image[at + 16:at + 16 + len(data)] = data


class Synthetic(unittest.TestCase):
    def test_terminal_generation_and_fallback(self):
        image = fixture()
        put(image, 0x3e0000, 0xfffffffd, profile())
        put(image, 0x3e4000, 0xfffffffe, profile())
        with self.assertRaisesRegex(check.Stop, "wrap"):
            check.check_slots(image)
        image = fixture()
        for data in (profile(1), profile(3)):
            put(image, 0x3e0000, 1, data)
            with self.assertRaisesRegex(check.Stop, "unexpected stored profile"):
                check.check_slots(image)
        for offset in (0, 6, 16, 48, 80, 144, 335):
            fallback = profile(0)
            fallback[offset] ^= 1
            put(image, 0x3e0000, 1, fallback)
            with self.subTest(offset=offset), self.assertRaises(check.Stop):
                check.check_slots(image)

    def test_synthetic_pins_and_restored_readback(self):
        # Bind only these blank test ranges, never replace on-disk reference pins.
        image = fixture()
        pins = [(off, n, check.hashlib.sha256(image[off:off+n]).hexdigest())
                for off, n, _ in check.PINS]
        with patch.object(check, "PINS", pins):
            check.verify(image, bytes(image), image.copy())
            for off, n, _ in pins:
                for index in (off, off + n - 1):
                    wrong = image.copy()
                    wrong[index] ^= 1
                    with self.assertRaisesRegex(check.Stop, "unrecognized loader"):
                        check.verify(wrong, bytes(wrong))
            for index in (0xD0F60, 0xD0FFF, 0xD1000, 0x3E4000, 0x3FFFFF):
                wrong = image.copy()
                wrong[index] ^= 1
                with self.assertRaisesRegex(check.Stop, "snapshots differ"):
                    check.verify(image, bytes(image), wrong)

    def test_sector_range(self):
        self.assertEqual((check.APP, check.APP_END, check.SECTOR_END, check.APP_LIMIT),
                         (0x10000, 0xD0F60, 0xD1000, 0x187000))
        self.assertEqual((check.SECTOR_END - check.APP) // check.SECTOR, 193)

    def test_full_snapshot(self):
        image = fixture()
        check.identical(image, image.copy())
        for length in (check.SIZE - 1, check.SIZE + 1):
            with self.assertRaises(check.Stop):
                check.identical(bytes(length), bytes(length))
        for offset in (0, 0x8000, 0x9000, 0xffff, 0x10000, 0xd0f60, 0xd0fff,
                       0xd1000, 0x187000, 0x3e0000, 0x3e4000, 0x3fffff):
            other = image.copy()
            other[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(check.Stop):
                check.identical(image, other)

    def test_select_saved(self):
        image = fixture()
        check.check_slots(image)
        put(image, 0x3E0000, 3, profile(0))  # valid but newer, not paired
        with self.assertRaises(check.Stop):
            check.check_slots(image)
        put(image, 0x3E0000, 3, profile())
        check.check_slots(image)
        image[0x3E4000:0x3E8000] = b"\xff" * 16384
        check.check_slots(image)
        with self.assertRaises(check.Stop):
            check.check_slots(b"\xff" * 4194304)

    def test_corrupt_or_ambiguous(self):
        for seq in (0, 1, 4, 0xfffffffe, 0xffffffff):
            image = fixture()
            put(image, 0x3e4000, seq, profile())
            with self.subTest(seq=seq), self.assertRaises(check.Stop):
                check.check_slots(image)
        for offset in (0x3e0000, 0x3e0010, 0x3e4008, 0x3e400c, 0x3e4010):
            image = fixture()
            image[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(check.Stop):
                check.check_slots(image)

    def test_malformed_with_new_crc(self):
        for offset, value in ((0, 0), (4, 0), (5, 7), (6, 0), (6, 193), (7, 1),
                              (7, 3), (8, 127), (11, 255), (144, 0)):
            image = fixture()
            data = profile()
            data[offset] = value
            put(image, 0x3e4000, 2, data)
            with self.subTest(offset=offset, value=value), self.assertRaises(check.Stop):
                check.check_slots(image)

    def test_cli_rejects_aliases_nonfiles_and_unpinned_data_privately(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            a = folder / "private-test-marker"
            a.write_bytes(fixture())  # no loader or firmware
            b = folder / "different-file"
            b.write_bytes(a.read_bytes())
            link, alias, fifo = (folder / n for n in ("symlink", "hardlink", "fifo"))
            link.symlink_to(a)
            alias.hardlink_to(a)
            os.mkfifo(fifo)
            for path in (a, alias, link, folder, fifo, folder / "absent", b):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                    self.assertEqual(check.main([a, path]), 1)
                self.assertTrue(out.getvalue().startswith("STOP:"))
                self.assertNotIn(root, out.getvalue())
                self.assertNotIn(a.name, out.getvalue())
                self.assertNotIn("testonly", out.getvalue())
            with self.assertRaisesRegex(check.Stop, "reused"):
                seen = set()
                check.read_capture(a, seen)
                check.read_capture(alias, seen)
            with self.assertRaisesRegex(check.Stop, "unrecognized loader"):
                check.verify(a.read_bytes(), b.read_bytes())


if __name__ == "__main__":
    unittest.main()
