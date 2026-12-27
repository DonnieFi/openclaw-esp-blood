"""Local unittest for eyes.py. No hardware, network, or foreign paths."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import unittest
from pathlib import Path

import eyes

ROOT = Path(__file__).resolve().parent
EYES = ROOT / "eyes.py"
PINNED_CUSTOM = (
    '{"pin":8,"level":0,"waveform":"blue-eyes-v2",'
    '"frames":"ff00000000ff022600ff00ff00ff02ee","repeat":2}\n'
)


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(EYES), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class CliTests(unittest.TestCase):
    def test_callsign_exact(self) -> None:
        result = run("callsign")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            result.stdout,
            '{"pin":8,"level":0,"waveform":"blue-eyes-v1"}\n',
        )

    def test_stop_exact(self) -> None:
        result = run("stop")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            result.stdout,
            '{"pin":8,"level":0,"waveform":"blue-eyes-stop"}\n',
        )

    def test_custom_pinned_repeat(self) -> None:
        result = run(
            "custom",
            "red/blue@550",
            "#00ff00/ff00ff@750",
            "--repeat",
            "2",
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout, PINNED_CUSTOM)
        payload = json.loads(result.stdout)
        self.assertEqual(
            list(payload),
            ["pin", "level", "waveform", "frames", "repeat"],
        )
        self.assertEqual(len(payload["frames"]), 32)
        self.assertEqual(payload["frames"], payload["frames"].lower())

    def test_custom_default_repeat_is_one(self) -> None:
        result = run("custom", "white/off@200")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["repeat"], 1)
        self.assertEqual(payload["frames"], "ffffff00000000c8")
        self.assertEqual(payload["waveform"], "blue-eyes-v2")

    def test_named_colours_and_hex_case(self) -> None:
        result = run(
            "custom",
            "ORANGE/Teal@200",
            "violet/GREEN@300",
            "#AaBbCc/DeF012@400",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(
            payload["frames"],
            "ffa50000808000c8" "ee82ee00ff00012c" "aabbccdef0120190",
        )

    def test_callsign_rejects_extra(self) -> None:
        result = run("callsign", "--repeat", "2")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_unknown_command(self) -> None:
        result = run("boot")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_bad_colour_duration_and_shape(self) -> None:
        cases = [
            ["custom", "chartreuse/blue@200"],
            ["custom", "#fff/blue@200"],
            ["custom", "#00ff00ff/blue@200"],
            ["custom", "red/blue@199"],
            ["custom", "red/blue@30001"],
            ["custom", "red/blue@"],
            ["custom", "red@200"],
            ["custom", "red/blue/green@200"],
            ["custom", "red/blue@200ms"],
            ["custom", "red/blue@200", "--repeat", "0"],
            ["custom", "red/blue@200", "--repeat", "13"],
            ["custom", "red/blue@200", "--repeat", "nope"],
            ["custom"],
        ]
        for args in cases:
            with self.subTest(args=args):
                result = run(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("{", result.stdout)


class EncodeTests(unittest.TestCase):
    def test_boundaries_accepted(self) -> None:
        one = eyes.custom_params(["off/off@30000"], 1)
        self.assertEqual(one["frames"], "0000000000007530")
        self.assertEqual(one["repeat"], 1)
        pair = eyes.custom_params(["red/blue@7500", "white/black@7500"], 2)
        self.assertEqual(pair["repeat"], 2)
        self.assertEqual(len(pair["frames"]), 32)
        full = eyes.custom_params(["off/off@1250"] * 24, 1)
        self.assertEqual(len(full["frames"]), 24 * 16)
        self.assertTrue(full["frames"].endswith("04e2"))
        self.assertEqual(
            eyes.custom_params(["#00ff00/ff00ff@200"], 12)["repeat"],
            12,
        )

    def test_does_not_prescale_to_peak_96(self) -> None:
        payload = eyes.custom_params(["white/red@200"], 1)
        self.assertTrue(payload["frames"].startswith("ffffff"))
        self.assertNotIn("606060", payload["frames"])

    def test_edges_rejected(self) -> None:
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params([], 1)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["off/off@200"] * 25, 1)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["off/off@199"], 1)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["off/off@30001"], 1)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["off/off@30000"], 2)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["red/blue@7500", "red/blue@7501"], 2)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["off/off@1250"] * 24, 2)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["off/off@200"], 0)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["off/off@200"], 13)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["off/off@200"], True)
        with self.assertRaises(eyes.TimelineError):
            eyes.parse_colour("#red")
        with self.assertRaises(eyes.TimelineError):
            eyes.parse_colour("  ")

    def test_total_exactly_30000(self) -> None:
        payload = eyes.custom_params(["teal/violet@200"] * 15, 10)
        # 200*15*10 = 30000
        self.assertEqual(payload["repeat"], 10)
        self.assertEqual(len(payload["frames"]), 15 * 16)
        with self.assertRaises(eyes.TimelineError):
            eyes.custom_params(["teal/violet@200"] * 15, 11)

    def test_source_stays_offline(self) -> None:
        tree = ast.parse(EYES.read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        self.assertEqual(modules, {"__future__", "argparse", "json", "sys"})
        text = EYES.read_text(encoding="utf-8")
        for banned in ("socket", "urllib", "requests", "subprocess", "serial"):
            self.assertNotIn(banned, text)


if __name__ == "__main__":
    unittest.main()
