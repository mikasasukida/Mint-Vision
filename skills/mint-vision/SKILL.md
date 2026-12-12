---
name: mint-vision
description: Use the local Mint Vision tools for on-demand Windows screenshots or an explicitly started, short observation of Notepad in the current local Dot conversation.
---

# Mint Vision

Use the `mint-vision-local` MCP tools only for a request that needs local computer context.

- For a fresh connectivity check, call `ping` once and report its returned code exactly. The code is random per call and is also written to the local call log.
- For “what window is open?”, “what app am I using?”, or equivalent, call `get_active_window`. Report the returned title and process name; do not infer them from chat history.
- For connected display layout or a requested display index, call `list_monitors`; indexes are one-based and ordered from top to bottom, then left to right.
- Call `capture_screen` only when the user explicitly asks you to look at or describe the screen. It can capture the virtual desktop, one monitor, or the current foreground window. It returns one current screenshot to the conversation and does not save a file. Do not capture periodically or relay it elsewhere without a request.
- Call `check_screen_change` only when the user explicitly asks whether a screen has changed. It compares against the previous call in this server process and retains only a 32×18 sampled RGB signature in memory. The first call establishes a baseline; a restarted server has no baseline. Never loop or poll this tool.
- For an explicit short live observation request, call `start_window_watch` directly from the current local Dot conversation. Tell the user to click **Start watching** in the Windows panel and switch to the test Notepad window. In that same conversation, wait with `next_window_change`, read each returned image and report its visible content immediately, then wait for the second change without requiring another user message. Keep waiting only during `awaiting_consent`, `arming`, or `watching`. On `complete`, consume any remaining image once and finish. Call `stop_window_watch` if the user asks to stop or the voice conversation ends. The control panel also has a Stop button.
- Call `get_time` only when the user asks for the computer's current local time.
- Call `open_notepad` only when the user explicitly asks to open Notepad. Do not treat a general computer-operation request as authorization for this action.
- If a call fails, say it failed. Never invent a tool result or claim that the tool ran based on a prior result.
- Mint Vision has no mouse or keyboard control. For computer actions, use the existing ChatGPT desktop computer-use flow and its permission prompts.
