# Mint Vision 架构与 Phase 1 实现

## 当前调用链

```text
Dot / ChatGPT Desktop local thread
          │ MCP stdio (JSON-RPC)
          ▼
 plugin.json + mcp.json + mint-vision skill
          │ launches `py -3`
          ▼
 src/mint_vision_server.py
   ├─ ping / get_time
   ├─ get_active_window: Win32 foreground title/process/bounds
   ├─ list_monitors: Win32 EnumDisplayMonitors
   ├─ capture_screen: Win32 GDI → scaled in-memory PNG → MCP image
   ├─ check_screen_change: manual snapshots → small in-memory signature
   └─ open_notepad: explicit request only
```

No HTTP port, tunnel, external API, OCR engine, recording daemon, or model is involved. The desktop plugin host launches the server over stdio. Standard output is reserved for MCP JSON-RPC; diagnostics go to stderr.

## Phase 1 visual surface

- `get_active_window` returns the foreground window title, process name, PID, and screen bounds. It does not capture pixels.
- `list_monitors` returns one-based display indexes, physical bounds, device labels, and primary status. Index order is top-to-bottom, then left-to-right.
- `capture_screen` takes exactly one screenshot when called. `target` selects `virtual_desktop`, `monitor`, or `active_window`; the returned PNG is scaled to the requested maximum dimension (default 1920; maximum 4096). The image exists only in process memory and the MCP result.
- `check_screen_change` compares a manually requested capture with the previous call in the same server process. It captures at a maximum 512-pixel edge, samples 32×18 RGB points, returns a normalized mean difference and threshold result, and retains only that 1728-byte RGB signature per target in memory. A first call establishes a baseline and cannot tell whether the screen changed before that call. Restarting the MCP process clears all baselines.
- Neither screenshot capture nor change comparison runs in the background. Change comparison is not a screen-change watcher and does not inject frames into an ongoing Dot voice session by itself.

The GDI path scales directly into the output bitmap rather than retaining a second full-resolution bitmap. This reduces peak memory by design; actual capture latency and resource use still require measurement on the target displays. Protected video, secure desktops, elevated windows, and some GPU overlays may yield blank or partial captures.

## Data handling

| Data | Lifetime and destination |
|---|---|
| Ping code | Returned to the calling conversation and written to local JSONL for experiment correlation. |
| Time/window/monitor result | Returned on demand; local log stores only metadata. Window title and monitor labels are not written to the log. |
| Screenshot | Captured in process memory and returned as MCP image content. Not written to disk by this server. The host/model may process the returned image under the account's normal data handling. |
| Change signature | 32×18 sampled RGB bytes per target, retained only in MCP process memory to compare the next explicit call; cleared when that process exits. No full frame is retained. |
| Call log | `logs/phase0-calls-YYYYMMDD.jsonl` next to the server file. Git ignores these logs. Contains tool name, local/UTC time, duration, outcome, request ID, ping code, target, dimensions, image byte count, and screen difference summary; no title, monitor label, OCR text, or pixels. |

## Trust and boundaries

- The MCP process runs as the signed-in Windows user. It can read screen pixels and the foreground window whenever the host invokes its tools.
- The bundled skill limits screen reads to explicit requests, but prompt guidance is not an OS access-control boundary. Use the desktop app's plugin controls or uninstall the plugin to revoke this route.
- `open_notepad` can change focus and create a window. It does not type into Notepad or manipulate other applications.
- `check_screen_change` is an on-demand comparison, not permission to poll or monitor continuously.

## OCR decision

OCR is not implemented yet. Microsoft's `Windows.Media.Ocr` API has an important deployment constraint: it is documented as supported only for desktop apps with MSIX package identity. The current stdio MCP server is launched as a Python process, so the Windows OCR API cannot be assumed to work in this process. Screenpipe is a candidate for OCR/accessibility data, but its persistent capture service and retention/filtering settings need a deliberate privacy and resource review before installation. See [research.md](research.md#ocr-provider-check).

## Continuous input decision

The local capture path is already present and the user reports testing `capture_screen` and `list_monitors`. The unresolved part is proactive delivery into the same live Dot voice conversation. The candidate path is a local screen-change watcher plus MCP Events, with the stdio server reached through OpenAI Secure MCP Tunnel. Events carry a frame ID, not image bytes; Dot then calls the existing MCP image tool. Official documentation promises asynchronous delivery to the subscribed chat, not that an event joins an active voice turn, so this link must be tested before building the watcher.

The separate [MCP Event probe](event-probe.md) is implemented and passes local protocol, signing, callback-validation, and encrypted-store smoke checks. It is not yet connected to a Platform tunnel or tested in Dot. Next, connect it through Secure MCP Tunnel and deliver a fresh random code during a live Dot voice call. Record callback delivery, message destination, spoken response, latency, task/thread creation, and call continuity. If that reaches the active call, have the event trigger the existing `capture_screen` path. Only then add an explicitly started/stopped, change-driven capture loop with no disk storage and a short in-memory frame buffer. See [research.md](research.md#持续视觉输入与-dot-实时语音) for the route and acceptance evidence.

## Remaining Phase 1 work

- Test list/capture behavior on the actual single- and multi-monitor setup, including a negative-coordinate monitor and foreground-window bounds.
- Measure capture and change-check duration and memory on actual display resolutions.
- Compare OCR approaches (MSIX helper process, optional local OCR package, or Screenpipe) with supported Chinese/English text, process cost, and data-retention behavior.
- Add OCR only after selecting and pinning an implementation; keep OCR results out of local logs.
- Test whether one image tool result returns visibly and intelligibly during the existing Dot voice session. Local capture capability alone does not prove voice-session visual continuity.
- User reports `capture_screen` and `list_monitors` were tested and confirms that on-demand capture is not continuous screen sharing. Results for `check_screen_change`, live Appshot, and Dot event delivery are not yet documented.
