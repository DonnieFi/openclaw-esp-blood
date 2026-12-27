"""Adapter-neutral application contract. The runner supplies a trusted offline RV32 rig."""
import json

REFERENCE = "f11e2f79c7c94e05b3bdb92740ebc1112d91a04b9d654fef9969e3219cabda86"
COMMANDS = ["device.info", "wifi.status", "gpio.mode", "gpio.read", "gpio.write", "device.status"]


def require(value, where):
    if not value:
        raise AssertionError(where)


def requests():
    info = yield 1, "device.info", {}, None
    require(info["applicationLanguage"] == "Blood" and info["modelIdentifier"] == "esp32c6", "info")
    wifi = yield 1, "wifi.status", {}, None
    require(wifi["connected"] and wifi["ip"] != "0.0.0.0", "lease")
    mode = yield 1, "gpio.mode", {"pin": 8, "mode": "output"}, None
    require(mode["owner"] == "rmt", "RMT ownership")
    pin = yield 1, "gpio.read", {"pin": 9}, None
    require(pin == {"pin": 9, "level": 1}, "released BOOT")
    args = {"pin": 8, "level": 0, "waveform": "blue-eyes-v2",
            "frames": "00600000006000c8", "repeat": 1}
    play = yield 1, "gpio.write", args, "single-frame"
    require(play["accepted"] and play["frames"] == 1, "single frame")
    status = yield 250, "device.status", {}, None
    require(status["sessionSaved"] and status["sessions"] == 1 and not status["errors"], "session")
    led = status["led"]
    require(led["completed"] == led["frames"] == led["runs"] == 1, "completion")
    require(not led["active"] and led["left"] == led["right"] == led["faults"] == 0, "clear")


def replay(rig, name, digest):
    """Run two independent CPU instances. Only the simulated flash crosses the reset."""
    saved = rig.record(0)
    for resumed in (False, True):
        peer = rig.GatewayFixture(requests(), resumed=resumed, with_key=True)
        board = rig.Machine(name, rig.Wire(peer), saved)
        require(board.sha == digest, "ELF does not match independently pinned digest")
        board.run(5500)
        require(board.stopped == "plan-complete" and peer.complete, "incomplete plan")
        require(peer.upgrades == peer.signature_count == 1 and peer.pong, "handshake")
        require(peer.kinds == COMMANDS and peer.response_count == len(COMMANDS), "reply order")
        require(min(board.traffic) > 0, "no frame traffic")
        require(board.persisted == ([] if resumed else [2]), "unexpected writes")
        saved = board.flash
        require(saved == rig.record(2), "wrong persistent record")
        require(len(board.frames) == 2, "wrong number of RMT starts")
        (start, left, right), (end, off0, off1) = board.frames
        require((left, right, off0, off1) == (0x006000, 0x000060, 0, 0), "pixel data")
        require(200 <= end - start <= 203, "simulated duration")
        print(json.dumps(dict(elf=board.sha, resumed=resumed, verified_signatures=peer.signature_count,
                              replies=peer.response_count, settings_writes=len(board.persisted),
                              simulated_ms=end-start)))
