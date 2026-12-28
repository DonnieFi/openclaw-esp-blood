"""Offline signed reconnect and restart checks for the raw-media simulator."""
import raw_slots
from replay import require
from strict_replay import exact


def status(sessions, saved):
    reply = yield 180, "device.status", {}, None
    exact(reply, sessions=sessions, reconnects=sessions - 1, invocations=sessions,
          errors=0, sessionSaved=saved)


def exercise(board, digest, *peers):
    require(board.sha == digest, "wrong image")
    board.run(5500)
    require(board.stopped == "plan-complete", "incomplete plan")
    for peer in peers:
        require(peer.upgrades == peer.signature_count == 1 and peer.pong, "handshake")
        require(peer.complete and peer.response_count == 1 and
                peer.kinds == ["device.status"], "status")


def reconnect(rig, name, digest, fault, with_key):
    class Machine(rig.Machine):
        down_to = 0
        loads = 0
        attempts = 0

        def hardware(self, m, pc, size, name):
            if name == "wifi_rt_status" and self.ms < self.down_to:
                return self.ret(0)
            if name == "wifi_flash_load":
                self.loads += 1
                # Boot reads normally. Only the first save's prerequisite read is short.
                short = fault == "short" and self.loads == 2
                self.read_size = raw_slots.PROFILE if short else raw_slots.MEDIA
            if name == "wifi_flash_save":
                self.attempts += 1
                if self.attempts == 1 and fault in ("denied", "dropped"):
                    addr, count = self.args(2)
                    require(self.loaded == count == raw_slots.MEDIA, "save without full read")
                    require(bytes(m.mem_read(addr, count)) == rig.record(2), "save snapshot")
                    return self.ret(-1 if fault == "denied" else 0)
            return super().hardware(m, pc, size, name)

    class Disconnect(rig.GatewayFixture):
        def tick(self, board):
            if not self.complete:
                return super().tick(board)
            # Inspect the first reply's media before allowing the retry.
            require(board.flash == rig.record(0 if fault else 2), "before reconnect")
            require(board.persisted == ([] if fault else [2]), "unexpected write")
            require(board.attempts == (0 if fault == "short" else 1), "before retry")
            if fault == "short":
                require(board.loaded == raw_slots.PROFILE, "short read not reached")
            if fault == "dropped":
                require(board.loads >= 3, "readback")
            board.down_to = board.ms + 250
            board.wire = rig.Wire(second)

    first = Disconnect(status(1, not fault), resumed=False, with_key=True)
    second = rig.GatewayFixture(status(2, True), resumed=True, with_key=with_key)
    board = Machine(name, rig.Wire(first), rig.record(0))
    exercise(board, digest, first, second)
    require(board.attempts == (2 if fault in ("denied", "dropped") else 1), "save attempts")
    require(board.persisted == [2] and board.flash == rig.record(2), "saved snapshot")

    # Only the actual media crosses the reset, not the session in RAM.
    peer = rig.GatewayFixture(status(1, True), resumed=True, with_key=False)
    restarted = rig.Machine(name, rig.Wire(peer), board.flash)
    exercise(restarted, digest, peer)
    require(not restarted.persisted and restarted.flash == board.flash, "restart")


def run(base, name, digest):
    rig = raw_slots.make_rig(base)
    for fault, with_key in ((None, True), ("denied", True), ("dropped", False), ("short", False)):
        reconnect(rig, name, digest, fault, with_key)
