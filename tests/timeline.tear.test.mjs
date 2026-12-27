import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const resolve = createRequire(process.env.TEAR_ROOT
  ? process.env.TEAR_ROOT + "/package.json" : import.meta.url).resolve;
const { gen, property } = await import(resolve("@anomaly/tear/pbt"));
const { propTest } = await import(resolve("@anomaly/tear/pbt/node"));

const cli = fileURLToPath(new URL("../blood-node/chat/eyes.py", import.meta.url));
const rgb = gen.int({ min: 0, max: 0xffffff });
const hex = (n, width) => n.toString(16).padStart(width, "0");

propTest("a one-step show preserves both colours and rejects excess total duration",
  property(rgb, rgb, gen.int({ min: 200, max: 30000 }), gen.int({ min: 1, max: 12 }),
    (a, b, ms, repeat) => {
      const step = hex(a, 6) + "/" + hex(b, 6) + "@" + ms;
      const run = () => execFileSync("python3", [cli, "custom", step, "--repeat", String(repeat)],
        { encoding: "utf8", stdio: "pipe" });
      if (ms * repeat > 30000) {
        assert.throws(run, e => e.status !== 0 && !e.stdout && /30000/.test(e.stderr));
      } else {
        assert.deepEqual(JSON.parse(run()), {
          pin: 8, level: 0, waveform: "blue-eyes-v2",
          frames: hex(a, 6) + hex(b, 6) + hex(ms, 4), repeat,
        });
      }
    }));
