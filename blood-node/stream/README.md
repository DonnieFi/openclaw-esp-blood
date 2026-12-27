# stream — bounded WebSocket text receiver

Pure Blood 0.0.25; no capabilities or heap-backed containers. Declare `stream` and its sibling `ws` in their common Blood workspace. The consumer depends on `stream` and owns one `stream.Decoder.new()` per connection. Keep it in long-lived storage, not on a small task stack: its message array alone is 48 KiB.

- Call `d.feed(bytes)` on each **new** input slice, advancing by its return value even when `d.event == 0`. The decoder owns incomplete header/payload bytes. It never borrows the input after returning.
- A nonzero event blocks further reads (returns zero) until acknowledged. At `1`, use `d.msg[0..d.n]` as one complete UTF-8 text message. At `9` (ping) or `10` (pong), use `d.ctl[0..d.cn]` as opaque bytes. On ping the caller sends a masked pong echoing that payload. Call `d.consume()` after handling the event, then feed the unread suffix before the next transport read. Ping and pong preserve any unfinished text.
- At `8` (close), the control payload is empty or a valid two-byte status and optional UTF-8 reason. Accepted status ranges: 1000–1003, 1007–1014, 3000–4999. At `255` input failed validation. Stop decoding this connection in either case; the parent owns close handling. Never process a leftover suffix after a terminal event.
- Use `d.reset()` on a new connection. It discards all pending state and lengths but does not erase backing storage. Treat the public fields as read-only; only the prefix selected by the event is ready.

The `ws.parse` checks are applied to two- or four-byte server frame headers. No binary messages, extensions, masking, non-minimal lengths or 64-bit lengths are accepted. The default message limit is 24,576 bytes, including across continuations. Blue Eyes explicitly calls `gateway_profile()` on the idle decoder for a 49,152-byte limit, including across reconnects. The C6 received a 34,489-byte text frame immediately after authentication on the test gateway. Larger messages fail closed. Control frames are limited to 125 bytes. UTF-8 is checked once over the completed text, even for code points split between frames. The caller enforces connection and slow-reader timeouts.

Run `blood check` and `blood test --engine native -k stream` in a workspace containing both packages.
