# Mint Vision｜薄荷视觉

Mint Vision connects local Windows context to the existing ChatGPT Dot. It does not create another assistant, model, or speech stack.

## Status

- Phase 0 feasibility work is complete. The recorded voice-session evidence confirms a fresh local `ping` call returned through the same Dot call without interrupting it; the user has since confirmed the test round is finished. See [docs/test-results.md](docs/test-results.md) for the evidence boundary.
- Phase 1 implementation now exposes on-demand foreground-window details, connected-monitor enumeration, one-shot screenshots for the full virtual desktop / a selected monitor / the foreground window, and manual screen-change comparison.
- A single local task returned a fresh screenshot to the original Dot conversation, and the user confirmed Dot read its text aloud in the same call. Version 0.3.1 adds a short Notepad observation for testing two change-triggered updates from one task. Repeated delivery during the call still needs a live trial.
- The separate synthetic MCP Events probe authenticated to Secure MCP Tunnel. The desktop STDIO trial did not establish an event subscription. See [docs/event-probe.md](docs/event-probe.md).
- The local tools save no screenshot files. The Notepad trial keeps pending screenshots in memory for up to 20 seconds, with a visible consent and stop panel.
- OCR remains under evaluation because Windows' built-in OCR API requires MSIX package identity, while the MCP server currently runs as a regular Python process.

## Install and update

Install or update from the repo-local marketplace with `codex plugin add mint-vision-phase0@mint-vision-local`. The current package version is `0.3.1`. Open a new local task after updating so it can discover the new tool schema. The observation panel uses Python's bundled Tkinter on Windows.

The MCP process uses Python's standard library only and listens on no TCP port. Tool logs are written next to the installed server copy; screenshots, window titles, monitor names, and OCR text are excluded from logs.

## Project map

- [docs/research.md](docs/research.md): official extension research, Screenpipe notes, and OCR feasibility.
- [docs/feasibility.md](docs/feasibility.md): Phase 0 route assessment and evidence status.
- [docs/architecture.md](docs/architecture.md): Phase 1 capture surface and privacy boundaries.
- [docs/test-results.md](docs/test-results.md): experiment procedure and recorded evidence.
- [docs/event-probe.md](docs/event-probe.md): setup and live-call event-delivery experiment.
- [src/mint_vision_server.py](src/mint_vision_server.py): local MCP server.
- [src/mint_vision_event_probe.py](src/mint_vision_event_probe.py): separate synthetic MCP Events probe; contains no screen-capture tools.
- [skills/mint-vision/SKILL.md](skills/mint-vision/SKILL.md): conservative tool-use instructions.

## Safety scope

`capture_screen` and `check_screen_change` run on demand. `start_window_watch` presents a consent panel for the bounded Notepad trial. It stops on focus loss, the Stop button, two changes, or the time limit. `open_notepad` runs only after an explicit request.
