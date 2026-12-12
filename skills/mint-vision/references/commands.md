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
| `start_window_watch` | Start a detached watcher on the active/specified window | `--hwnd` or `--title`, `--interval`, `--threshold`, `--debounce-ms`; `--screen` opts into the whole desktop |
| `next_window_change` | Poll one queued event | `--watch_id`, `--timeout_seconds` |
| `stop_window_watch` | Ask the watcher to stop | `--watch_id` |
| `execute_action` | Report action capability boundary | optional JSON `--action` |
| `get_action_result` | Report action capability boundary | `--action_id` |

Screenshot commands return local paths and metadata. They do not attach images to a Dot conversation.

`read_screen_text` is not OCR. Check its `partial`, `truncated`, and source-count fields. Some apps, including Windows Terminal configurations, expose control labels but not the visible terminal buffer.
