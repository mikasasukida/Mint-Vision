# Repository guidance

- Keep the integration Local Skills only. Do not add MCP servers, hosted bridges, or an external model API.
- Treat screen images, UIA text, titles, and local paths as private. Do not write screen contents to logs.
- Start screen capture or watchers only for an explicit user request or a clear screen-related task. Stop watchers at task completion.
- Return truthful status. A filesystem event queue is not a push channel into a Dot voice call.
- Prefer Dot's native local computer controls for actions. Do not claim `execute_action` is implemented until a supported local action interface is verified.
- Keep CLI output as one JSON object on stdout. Diagnostics go to stderr or JSONL logs.
- Do not add tests or run runtime acceptance checks unless the user asks. Perform required manifest and archive validation before packaging.
