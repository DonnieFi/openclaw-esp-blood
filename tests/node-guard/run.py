"""Run the native10 Player characterizations without touching the firmware workspace."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
scratch = root / ".local" / "node-guard"
scratch.mkdir(parents=True, exist_ok=True)

with tempfile.TemporaryDirectory(dir=scratch) as tmp:
    pkg = Path(tmp)
    # Only the Player and its cue and hex helpers; no app or network package.
    (pkg / "package.blood").write_text('Package {\n    name: "eyes"\n    version: "0.1.0"\n    caps: []\n}\n')
    for name in ("cue", "hex_stock", "pattern", "wire"):
        shutil.copyfile(root / "blood-node" / "core" / f"{name}.blood", pkg / f"{name}.blood")
    shutil.copyfile(here / "guard_tests.blood", pkg / "guard_tests.blood")
    subprocess.run(
        ["blood", "test", "--engine", "native", "--db", str(pkg / "db")],
        cwd=pkg, env=dict(os.environ, TMPDIR=tmp, BLOOD_NO_VERDICT_CACHE="1"), check=True,
    )
