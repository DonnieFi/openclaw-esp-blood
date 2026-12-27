# Stock handshake hex helper → Blood

`hex_byte.blood` is Vincent Koc's Blood Anything 0.3.0 automatic output, copied byte-for-byte from the passing workspace's `port.blood`. It exports `pub fn port(a0: i64) -> i64`; its verified input domain is integer byte values 0..255. It is **not** an unmodified conversion of the original C function. `hex_adapted.c` mechanically widens the `char` input and `int` output to `int64_t`, renames the function, and substitutes decimal ASCII values for C character literals. Branches, arithmetic and results are otherwise the same. An integrating caller must pass an unsigned byte value, not a sign-extended signed char, and must handle -1 as the non-hex sentinel. The node uses the renamed export [stock_hex](../core/hex_stock.blood) to avoid a collision with the cue selector.

## Provenance and license

Stock OpenClaw-ESP v1.4.1 at a734985d, `components/esp-openclaw-node/src/esp_openclaw_node_handshake.c`, SHA-256 `72c254bb447c465f1e4a8358153e93a2117127144faedca747f70f851eefe376`; function `static int hex(char value)`, lines 23–29. Its repository's Apache-2.0 license is included as `LICENSE.stock`. The adaptation is modified from that function, as described above. The reviewed input has no copyright notice in the file. Blood Anything 0.3.0 is an independent tool from `@vincentkoc/blood-anything` (its installed package contains its own MIT LICENSE); no package code is bundled here.

## Evidence

On x64 Linux, Blood 0.0.25 and Clang 19.1.7, all 256 byte values matched the original helper. These are exhaustive for the input byte domain, not proof that an entire firmware port is equivalent. The reference C input and unrenamed output are here for comparison; the application builds from the Blood packages, not this folder. See the [hardware report](../docs/hardware10.md) for integration results.
