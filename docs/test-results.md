# Acceptance record

Status as of 2026-12-12: implementation package assembled; partial host smoke evidence is available; full host acceptance is pending.

## Static package checks

- `plugin.json` and `.codex-plugin/plugin.json` parsed as JSON; names, versions, interface fields, and categories match.
- Skill metadata parsed as YAML; the repository-local and plugin skill copies match.
- `pyproject.toml` parsed as TOML.
- Python source passed `compileall` syntax compilation. This does not execute Windows APIs or verify runtime behavior.
- ZIP CRC and inventory checks passed; the package contains the root manifest, compatibility manifest, skill, and references, and contains no `mcp.json`.

| Test | Result | Evidence needed |
| --- | --- | --- |
| 01 — Skill discovery and `ping` | User-run: CLI `ping` succeeded, version 0.1.1 | Dot on connected Windows computer invokes `mint-vision`; CLI returns a request ID. |
| 02 — Local task during a Dot call | Not run | Confirm the local task starts while a call is active and Dot reads the response. |
| 03 — Delayed local task result | Not run | Confirm Dot can continue the specific local task and surface its result. |
| 04 — Screenshot image reading | Not run | Confirm the Dot local task can visually inspect a returned PNG, not just its path. |
| 05 — Repeated window observation | Not run | Confirm watcher events arrive via polling and repeated screenshots are read in one task. |
| 06 — Native action loop | Not run | Confirm Dot native local controls perform an explicitly requested action and can re-read the result. |
| 07 — Voice plus sustained observation | Not run | Requires a supported voice/session callback; current public Local Skills docs do not define one. |
| 08 — Fixed-interval repeated frames | Not run | With an explicitly selected window, receive/read at least two frames during one 20-second Dot call; verify the exact images, not just local event paths. |
| 09 — Latency stage timing | Not run | Compare capture/save/queue metrics with the Dot task's image-read and spoken-response times. |

## User-run local command observations

- `get_active_window` succeeded for Windows Terminal / PowerShell and returned window metadata.
- `capture_window --hwnd 1051852` succeeded and wrote a 1129 × 635 PNG. Image understanding was not verified from the path alone.
- `read_screen_text --hwnd 1051852` returned the Windows Terminal control tree and labels but no visible PowerShell commands or output. The old response said `partial: false`, which did not accurately signal name-only coverage.
- Version 0.1.2 now asks UI Automation `TextPattern` for visible text ranges and marks name/value-only coverage as partial. This behavior still needs a user-run Windows Terminal check after updating the installed runtime; Windows UI Automation may not expose the terminal buffer.
- Version 0.1.4 adds a bounded interval mode: selected window, first frame immediately, then one frame every chosen interval, with a required 1–300 second duration. The 2-second/20-second same-call delivery experiment has not yet been run.
- Interval events record capture, image-save, and queue timestamps/durations; dequeue responses add local queue delay. `watch_status` reports frames emitted and the latest JSONL write time. Dot's image-read completion and voice start are outside the local runtime's visibility.
- Dot reported one delayed local task took about 92 seconds including a requested 15-second wait; no individual stage times were available, so this is not a capture benchmark.

These are user-run command observations, not Dot skill-discovery, voice-call, or image-understanding acceptance. Manifest and archive validation are recorded separately in the task handoff.
