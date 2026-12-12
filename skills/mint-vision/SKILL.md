---
name: mint-vision
description: Use when the user asks OpenAI Dot to inspect a connected Windows screen, identify the active window, read accessible UI text, or watch for screen changes through the local Mint Vision runtime.
---

# Mint Vision

Use this skill from a Dot local Work or Codex task on the connected Windows computer. It connects Dot to a local read-only screen-observation runtime. It does not create a new assistant, call another model, or run an MCP server.

## Before using it

1. Confirm the user is asking about the local screen or a task that needs it. Do not capture the screen just because the skill is available.
2. The computer must be connected to Dot and the ChatGPT desktop app must be open. If the runtime is missing, explain that `scripts/install-local-skill.ps1` must be run once from the Mint Vision project.
3. Use this executable:

   ```powershell
   $mv = "$env:LOCALAPPDATA\MintVision\.venv\Scripts\python.exe"
   ```

4. Run `& $mv -m mint_vision.cli ping` first when availability is uncertain. Commands print one JSON object with `success`, `request_id`, `timestamp`, `command`, `data`, and `error` fields.

## Screen and window requests

- For the current app, call `get_active_window`.
- For a list of open windows, call `list_windows`.
- For a screenshot, call `capture_screen` or `capture_window`. The result contains a local image path. Inspect that image only with a host-provided local image-reading capability. A path by itself is not visual evidence; if no image-reading capability is available, say so and do not pretend to have seen the image.
- For visible text, call `read_screen_text`. It requests visible Windows UI Automation `TextPattern` ranges, then falls back to accessible values and control names. It is not optical character recognition. Check `partial`, `truncated`, and the source counts before treating the result as screen content. Some Windows Terminal configurations expose labels but not the terminal buffer; if the response contains only items from `uia_name`, report that the command/output text was unavailable. Canvas-based apps, video, games, remote desktops, and inaccessible controls may also return partial or no text.
- Do not include screenshot pixels or UI text in logs or send them to external services.

## Watching for changes

Start a watcher only when the user explicitly asks for ongoing observation or it is necessary for their requested task. By default, `start_window_watch` uses `--mode change`: it samples the active window at 2 samples per second, then applies a 5% changed-pixel threshold and 500 ms debounce before queuing a frame. Use `--hwnd` or `--title` for another window. Pass `--screen` only when the user wants the whole desktop observed.

For a bounded repeated-frame experiment, use `--mode interval` with an explicit `--hwnd` or `--title`, `--interval 2`, and `--duration-seconds 20`. This emits one frame immediately and then every 2 seconds without comparing image changes; it stops automatically after the requested duration (maximum 300 seconds). Poll `next_window_change` for each event and inspect the event's image path only with a host-provided local image-reading capability. A path alone does not prove Dot received or understood the image. Use `watch_status` to check the emitted-frame count and final state; stop early with `stop_window_watch` if the user asks. Events report `capture_duration_ms`, `image_save_duration_ms`, `capture_to_queue_ms`, and `queued_at`; polling adds `dequeued_at` and `queue_delay_ms`. These measure only through local queue pickup, not Dot's image-reading or voice-generation time. For a latency experiment, read each frame and respond briefly so the user can compare the call-side timing separately.

The watcher writes to a local queue. It does not push new images to Dot, wake Dot, or speak into an active voice call. Polling must happen in a local task, and the task must stop when the user no longer needs observation.

## Computer operations and voice

- Prefer Dot's native computer-control capability for clicks, typing, and navigation. Verify the resulting screen after each operation.
- `execute_action` and `get_action_result` currently report `native_action_required`; do not claim that this runtime performed an action.
- Dot can work on a local task while the user continues talking to it, but the public Local Skills documentation does not define a way for this runtime to inject events or images into the current voice stream. Report task results through Dot's normal task/conversation flow and do not claim direct voice-stream feedback.
- If an action may submit, send, delete, purchase, publish, or change account/security settings, make sure the user explicitly authorized it and follow Dot's native approval flow.

## Stop conditions

Stop a watcher when the task is complete, when the user asks to stop, or when the connected task is ending. If a command fails, return the actual error and do not retry indefinitely.
