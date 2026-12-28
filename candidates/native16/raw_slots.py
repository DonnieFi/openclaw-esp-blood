"""Offline raw media for the simulator only. The ELF owns A/B selection and writes."""
import struct
import zlib
from types import SimpleNamespace

import strict_replay
from replay import require

SLOT = 16384
MEDIA = 2 * SLOT
PROFILE = 336
MAGIC = 0x42435356  # blood-esp flash_store.c and abstore; little endian on media
HEADER = struct.Struct("<4I")


def slot(sequence, profile):
    require(len(profile) == PROFILE, "profile length")
    header = HEADER.pack(MAGIC, sequence, len(profile), zlib.crc32(profile))
    return (header + profile).ljust(SLOT, b"\xff")


def make_rig(base):
    first = slot(1, base.record(0))
    initial = first + b"\xff" * SLOT
    saved = first + slot(2, base.record(2))

    class RawMachine(base.Machine):
        read_size = MEDIA
        loaded = 0

        def hardware(self, m, pc, size, name):
            if name not in ("wifi_flash_load", "wifi_flash_save"):
                return super().hardware(m, pc, size, name)
            addr, count = self.args(2)
            require(count == MEDIA, "expected full raw media request")
            if name == "wifi_flash_load":
                require(len(self.flash) == count, "raw media size")
                m.mem_write(addr, self.flash)
                self.loaded = self.read_size
                return self.ret(self.loaded)
            require(self.loaded == MEDIA, "save without full read")
            require(self.flash == initial, "unexpected raw save")
            snapshot = bytes(m.mem_read(addr, count))
            require(snapshot == saved, "raw snapshot mismatch")
            self.flash = snapshot
            self.persisted.append(snapshot[SLOT + HEADER.size + 7])
            return self.ret()

    return SimpleNamespace(Machine=RawMachine, GatewayFixture=base.GatewayFixture,
                           Wire=base.Wire, record={0: initial, 2: saved}.__getitem__)


def short_read(rig, name, digest):
    class ShortRead(rig.Machine):
        # Leave a valid image in RAM: only checking the return length can reject it.
        read_size = PROFILE

        def mmio_write(self, *args):
            super().mmio_write(*args)
            if self.telemetry and self.telemetry[-1][0] == "bad_profile":
                self.stop("bad_profile")

    board = ShortRead(name, flash=rig.record(0))
    require(board.sha == digest, "wrong image")
    board.run()
    require(board.loaded == PROFILE and board.stopped == "bad_profile", "short read accepted")
    require(not board.persisted and board.flash == rig.record(0), "short read changed media")
    require(not board.station and not any(board.traffic) and not board.frames, "short read activity")


def run(base, name, digest):
    rig = make_rig(base)
    strict_replay.run(rig, name, digest)
    short_read(rig, name, digest)

    # B is newer and token-free. Only its CRC is wrong; A must resume without repair.
    newest = bytearray(slot(2, base.record(0)))
    newest[HEADER.size - 1] ^= 1
    rig.record = {2: slot(1, base.record(2)) + newest}.__getitem__
    strict_replay.bound_before_frame(rig, name, digest)
