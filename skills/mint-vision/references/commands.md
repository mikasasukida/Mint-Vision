# Mint Vision local CLI

Run commands with:

```powershell
$mv = "$env:LOCALAPPDATA\MintVision\.venv\Scripts\python.exe"
& $mv -m mint_vision.cli <command> [options]
```

| Command | Purpose | Key arguments |
| --- | --- | --- |
| `ping` | Check that the local runtime starts | none |
| `status` | Report OS, dependency, and runtime status | none |
| `get_active_window` | Get the focused window and process | none |
| `list_windows` | List visible top-level windows | `--include-hidden` |
| `capture_screen` | Save a full-desktop PNG | `--monitor INDEX` |
| `capture_window` | Capture a window by HWND or exact title | `--hwnd` or `--title` |
| `read_screen_text` | Read visible UI Automation text ranges, then accessible values/names | `--hwnd` or `--title`, `--max-depth` |
| `start_window_watch` | Start a detached change-detection watcher or bounded fixed-interval capture | `--mode change` (default) or `--mode interval`; interval mode requires explicit `--hwnd`/`--title`, `--interval`, and `--duration-seconds` (1–300); change mode uses `--threshold` and `--debounce-ms`; `--screen` is change-mode only |
| `next_window_change` | Poll one queued event | `--watch_id`, `--timeout_seconds` |
| `watch_status` | Read one watcher's state, emitted-frame count, and latest queue-write timing | `--watch_id` |
| `stop_window_watch` | Ask the watcher to stop | `--watch_id` |
| `execute_action` | Report action capability boundary | optional JSON `--action` |
| `get_action_result` | Report action capability boundary | `--action_id` |

Screenshot commands return local paths and metadata. They do not attach images to a Dot conversation.

`read_screen_text` is not OCR. Check its `partial`, `truncated`, and source-count fields. Some apps, including Windows Terminal configurations, expose control labels but not the visible terminal buffer.

For a same-call repeated-image experiment, use interval mode with the user-selected window, `--interval 2`, and `--duration-seconds 20`. It emits a frame immediately and then every 2 seconds, regardless of image differences. Poll each queued event and inspect the actual image only if the host has a local image-reading capability. A file path alone does not prove Dot received or understood the image.

Each event reports local capture/save/queue timestamps and durations. `next_window_change` adds `dequeued_at` and `queue_delay_ms`. These stop at local queue pickup; they do not measure when Dot finishes reading an image or begins speaking. During a same-call test, read each frame and respond briefly so the user can compare call-side response timing separately.
