# Architecture

```text
Dot conversation / call
        │
        ├── documented local Work or Codex task on connected Windows computer
        │                         │
        │                  Local Skill: mint-vision
        │                         │
        │                   JSON CLI (Python)
        │          ┌──────────────┼───────────────┐
        │          │              │               │
        │      Win32 windows    MSS capture    UI Automation text
        │                         │
        │                  local PNG + JSONL
        │                         │
        └── Dot task polls local change queue ────┘

No documented callback currently connects the queue directly to an active voice stream.
```

## Runtime boundaries

- `cli.py` is a short-lived command interface. It emits one normalized JSON envelope and returns.
- `capture.py` reads the desktop or an identified window and writes PNGs under the user's local runtime directory.
- `windows.py` uses Win32 APIs for active-window and top-level window information.
- `ocr.py` reads visible UI Automation `TextPattern` ranges when available, then falls back to `ValuePattern` values and control names. `partial` flags known limits; this is not OCR and cannot guarantee a complete screen transcription. Some apps, including Windows Terminal configurations, may expose control labels without exposing their visible text buffer.
- `watcher.py` starts a detached local process. Its default `change` mode samples and applies a pixel threshold/debounce before appending an event. Its bounded `interval` mode requires one explicit window, saves a frame immediately and then at fixed intervals, and stops after the requested duration. Both modes append events to JSONL; a Local Skill must poll the queue. Event timings separate capture, image save, queue insertion, and queue pickup; they cannot measure when Dot finishes visual analysis or starts speaking. Interval mode returns local image paths and does not prove voice-session image delivery.
- `actions.py` reports `native_action_required`; computer operation stays with Dot's native controls until a supported local API is verified.

## Runtime storage

Default path: `%LOCALAPPDATA%\MintVision\runtime\`.

- `screenshots/` contains explicit captures and change-event images.
- `events/<watch_id>/events.jsonl` is an append-only local queue.
- `events/<watch_id>/cursor.json` stores the consumer offset.
- `events/<watch_id>/stop` requests watcher shutdown.
- `logs/mint-vision.jsonl` stores command timing, IDs, status, and error codes only. It never stores screen text or image data.

The watcher is opt-in, stops when asked, and exposes its process ID for status checks. It is not an always-on service.
