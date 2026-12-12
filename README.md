# Mint Vision

Mint Vision is a Windows Local Skill and helper runtime for OpenAI Dot. It keeps the integration on the local computer: the skill tells Dot how to request screen information, and the Python runtime captures screens, lists windows, reads accessible UI text, and queues detected visual changes.

## Current boundary

Dot can use local skills and start local Work or Codex tasks when the computer is connected. The documented interface does not expose a callback that lets an unrelated local process inject images or events into an already active voice call. The watcher therefore queues events locally; Dot must poll the queue from a local task. This release does not claim continuous voice-stream injection or autonomous voice feedback.

This repository also contains a private, skills-only plugin package. It has no MCP server, hosted service, or additional model API.

## Install on Windows

Requirements: Windows 10 or 11, CPython 3.11+, and the ChatGPT desktop app signed in to the account that owns the Dot.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\install-local-skill.ps1
```

The installer creates `%LOCALAPPDATA%\MintVision`, creates a virtual environment, installs local Python dependencies, and copies the skill to `%USERPROFILE%\.agents\skills\mint-vision`. Restart the ChatGPT desktop app if Dot does not discover the skill. Connect this computer to Dot and grant local access in Dot's profile.

## Try the local interface

```powershell
& "$env:LOCALAPPDATA\MintVision\.venv\Scripts\python.exe" -m mint_vision.cli ping
& "$env:LOCALAPPDATA\MintVision\.venv\Scripts\python.exe" -m mint_vision.cli status
& "$env:LOCALAPPDATA\MintVision\.venv\Scripts\python.exe" -m mint_vision.cli get_active_window
& "$env:LOCALAPPDATA\MintVision\.venv\Scripts\python.exe" -m mint_vision.cli capture_screen
```

Every command prints one JSON envelope. Screenshots and runtime logs stay under `%LOCALAPPDATA%\MintVision\runtime`. `read_screen_text` first requests visible Windows UI Automation text ranges, then falls back to accessible values and control names. It is not OCR, and `partial` is true when the result is known to be limited or includes name-only/value-only content. Windows Terminal may expose its controls without exposing the visible terminal buffer; in that case the command cannot return the terminal's commands or output.

## Observe changes

Start a watcher only when asked, then poll for events and stop it when the task is done:

```powershell
$python = "$env:LOCALAPPDATA\MintVision\.venv\Scripts\python.exe"
$started = & $python -m mint_vision.cli start_window_watch --interval 0.5 --threshold 0.05 | ConvertFrom-Json
$watchId = $started.data.watch_id
& $python -m mint_vision.cli next_window_change --watch_id $watchId --timeout_seconds 30
& $python -m mint_vision.cli stop_window_watch --watch_id $watchId
```

The watcher samples at 2 FPS by default, uses a 5% changed-pixel threshold and a 500 ms debounce, and saves an image only when it emits an event. It observes the active window unless you pass `--screen`. It does not notify Dot by itself.

For a bounded delivery experiment, interval mode bypasses change detection and emits one frame immediately, then every 2 seconds (or the selected interval) for a required duration. It requires an explicit window handle/title, rejects whole-desktop capture, and stops after at most 300 seconds:

```powershell
$python = "$env:LOCALAPPDATA\MintVision\.venv\Scripts\python.exe"
$started = & $python -m mint_vision.cli start_window_watch --mode interval --hwnd 1051852 --interval 2 --duration-seconds 20 | ConvertFrom-Json
$watchId = $started.data.watch_id
for ($i = 0; $i -lt 10; $i++) {
    & $python -m mint_vision.cli next_window_change --watch_id $watchId --timeout_seconds 5
}
& $python -m mint_vision.cli watch_status --watch_id $watchId
```

Each event reports `capture_duration_ms`, `image_save_duration_ms`, and `capture_to_queue_ms`. Polling adds `queue_delay_ms` and `dequeued_at`; `watch_status` reports emitted-frame count and the last JSONL write time. These measure the local path through queue pickup, not Dot's image-reading or voice-generation time. This experiment can confirm repeated local captures and queue delivery; it does not establish that Dot can inspect every image in the same voice call.

## Computer actions

The helper does not duplicate Dot's native computer-control abilities. `execute_action` and `get_action_result` return an explicit `native_action_required` result until a supported local action contract is verified. In a local Dot task, prefer native controls and inspect the screen after each operation.

## Repository layout

- `skills/mint-vision/` — installable skill and plugin skill resources.
- `.agents/skills/mint-vision/` — repository-local skill discovery copy.
- `src/mint_vision/` — local Windows runtime and JSON CLI.
- `docs/` — architecture, research, voice boundary, and acceptance record.
- `scripts/` — local installation and environment diagnostics.

## Development status

This is the first clean implementation pass. Package validation is recorded in `docs/test-results.md`; real Dot discovery, live screen capture, OCR, continuous observation, and voice-call acceptance still require a Windows Dot session.
