# eyes.py

Offline operator CLI. Prints one compact OpenClaw gpio.write params object as JSON. It does not call hardware, open the network, or read config.

The firmware driver scales both eyes by the same factor so the brightest channel peaks at 96. Pass full RGB; do not pre-dim.

## Commands

```bash
python3 eyes.py callsign
python3 eyes.py stop
python3 eyes.py custom 'red/blue@550' '#00ff00/ff00ff@750' --repeat 2
```

`callsign` prints `{"pin":8,"level":0,"waveform":"blue-eyes-v1"}`.

`stop` prints `{"pin":8,"level":0,"waveform":"blue-eyes-stop"}`.

`custom` prints the same pin, level, and a `blue-eyes-v2` waveform, plus `frames` and `repeat` (default 1).

## Steps

Each argument is `LEFT/RIGHT@MS`. These names mean **pixel 0 / pixel 1 in wire order**. In the recorded USB-down view, the first split shows green on the viewer’s left (pixel 1). Use the reverse pair if matching that viewpoint.

- Colour: common name (`red`, `blue`, `orange`, `green`, `teal`, `violet`, `white`, `off`, …) or 6-digit RGB (`#00ff00` or `ff00ff`). Names and hex are case-insensitive. `green` is full `#00ff00`.
- Hold: decimal milliseconds, 200..30000.
- `frames`: concatenated 16-char lowercase hex words `LLLLLLRRRRRRMMMM` (left, right, hold).
- 1..24 frames, repeat 1..12, and `sum(holds) * repeat <= 30000`.

Invalid input prints a one-line `eyes:` error on stderr and no JSON. Exit 0 only after a successful print.

## Tests

```bash
python3 -m unittest test_eyes.py
```
