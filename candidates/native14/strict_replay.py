"""Additional offline gates for native14 and later. Supply the runtime-contract rig."""
from ipaddress import IPv4Address
from types import SimpleNamespace

import replay
from replay import require


def exact(reply, **expected):
    for field, value in expected.items():
        actual = reply[field]
        require(type(actual) is type(value) and actual == value, field)


def check_reply(name, command, reply):
    version = "0.1.0-" + name
    if command == "device.info":
        exact(reply, appVersion=version)
    elif command == "wifi.status":
        exact(reply, connected=True)
        text = reply["ip"]
        require(isinstance(text, str), "IPv4 string")
        ip = IPv4Address(text)
        require(not (ip.is_unspecified or ip.is_multicast or ip.is_loopback or ip.is_reserved),
                "unicast lease")
    elif command == "gpio.read":
        exact(reply, pin=9, level=1)
    elif command == "gpio.write":
        exact(reply, accepted=True, frames=1)
    elif command == "device.status":
        exact(reply, firmware="blue-eyes-blood/" + version, sessionSaved=True,
              sessions=1, errors=0)
        exact(reply["led"], active=False, completed=1, frames=1, runs=1,
              left=0, right=0, faults=0, clearPending=False, clearFault=False,
              outputKnown=True, physicalState="unknown")


def checked(plan, name):
    # Keep every request and assertion in the original contract.
    step = next(plan)
    while True:
        reply = yield step
        check_reply(name, step[1], reply)
        try:
            step = plan.send(reply)
        except StopIteration:
            return


def first_stop():
    # Before any color transaction, the real app must already own the driver.
    args = {"pin": 8, "level": 0, "waveform": "blue-eyes-stop"}
    stop = yield 1, "gpio.write", args, None
    exact(stop, stopping=True)
    status = yield 100, "device.status", {}, None
    exact(status["led"], active=False, completed=0, frames=0, runs=0, faults=3,
          clearPending=True, clearFault=True, outputKnown=False,
          physicalState="unknown", left=None, right=None)
    args = dict(args, waveform="blue-eyes-v1")
    result = yield 1, "gpio.write", args, None
    exact(result, error="UNAVAILABLE")


def bound_before_frame(rig, name, digest):
    peer = rig.GatewayFixture(first_stop(), resumed=True, with_key=True)
    board = rig.Machine(name, rig.Wire(peer), rig.record(2), fail_tx=True)
    require(board.sha == digest, "wrong image")
    board.run(3000)
    require(board.stopped == "plan-complete" and peer.complete, "incomplete plan")
    require(peer.upgrades == peer.signature_count == 1 and peer.pong, "handshake")
    require(peer.response_count == 3 and not board.persisted, "unexpected activity")
    require([(a, b) for _, a, b in board.frames] == [(0, 0)] * 3, "three failed OFFs")


def run(rig, name, digest):
    def fixture(plan, **kwargs):
        return rig.GatewayFixture(checked(plan, name), **kwargs)

    strict = SimpleNamespace(GatewayFixture=fixture, Machine=rig.Machine,
                             Wire=rig.Wire, record=rig.record)
    replay.replay(strict, name, digest)
    bound_before_frame(rig, name, digest)
