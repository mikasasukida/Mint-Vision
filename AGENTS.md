# Mint Vision contributor guidance

- Keep this project as an extension of the existing ChatGPT Dot/ChatGPT desktop experience. Do not add a separate assistant, speech recognizer, speech synthesizer, or model API client.
- Treat the official ChatGPT desktop plugin/MCP route as a candidate until a tool call is observed in the actual target voice session.
- In research documents, mark claims as **Officially documented**, **Observed locally**, **Tested**, **Inference**, or **Unknown**. A text or Codex call is not evidence for voice-call support.
- Screen capture defaults to on-demand. The user has authorized an opt-in live observation mode: only capture after an explicit start, stop on request or when the live observation ends, show a clear running state, and never persist screenshot files. Do not start a watcher by default.
- Do not collect ChatGPT credentials, tokens, conversation databases, or hidden client state.
- Do not add mouse/keyboard automation in Phase 0 or Phase 1. `open_notepad` is the only action tool and must only run when requested.
- Keep tool stdout reserved for MCP JSON-RPC. Send diagnostics to stderr. Keep local logs free of screenshot pixels, window titles, and OCR text.
- This server has no third-party runtime dependencies. If that changes, document the dependency and pin a supported version.
- Do not claim the voice acceptance criteria pass until the call log, returned value, user-observed voice continuity, and response timing have been recorded.
