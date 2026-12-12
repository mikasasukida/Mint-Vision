# Mint Vision｜薄荷视觉

Mint Vision connects local Windows context to the existing ChatGPT Dot. It does not create another assistant, model, or speech stack.

## Status

- Phase 0 feasibility work is complete. The recorded voice-session evidence confirms a fresh local `ping` call returned through the same Dot call without interrupting it; the user has since confirmed the test round is finished. See [docs/test-results.md](docs/test-results.md) for the evidence boundary.
- Phase 1 implementation now exposes on-demand foreground-window details, connected-monitor enumeration, one-shot screenshots for the full virtual desktop / a selected monitor / the foreground window, and manual screen-change comparison.
- The user reports `capture_screen` and `list_monitors` were tested. The capture works on demand; the next milestone is to push change-triggered frames into the same active Dot voice conversation. The push path is still unverified. Appshots are not the selected route.
- A separate synthetic MCP Events probe is ready for Secure MCP Tunnel testing. It sends only a fresh random text code; the OpenAI tunnel and same-call Dot delivery have not yet been tested. See [docs/event-probe.md](docs/event-probe.md).
- Screenshots are returned once and never written to disk. Change comparison retains only a 32×18 sampled RGB signature in memory between explicit calls. No background screen recording is implemented.
- OCR remains under evaluation because Windows' built-in OCR API requires MSIX package identity, while the MCP server currently runs as a regular Python process.

## Install and update

The repo-local marketplace is a local test source. The current package version is `0.2.1`, and the local Codex plugin CLI reports it installed and enabled. Its command is `codex plugin add mint-vision-phase0@mint-vision-local`. The already-open conversation can retain the old tool schema; restart or reopen the ChatGPT Desktop host before expecting the Phase 1 tools and screenshot parameters to appear.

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

Screen tools run only when called. `check_screen_change` is an explicit two-sample comparison, not continuous monitoring. This project currently has no OCR or mouse/keyboard automation. `open_notepad` remains the only action tool and runs only after an explicit request.
